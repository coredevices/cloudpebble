import re
import uuid
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from django.utils.translation import gettext as _
from github import UnknownObjectException, GithubException
import ide.git
from ide.models.project import Project
from ide.tasks.git import do_github_push, do_github_pull
from utils.redis_helper import redis_client
from utils.td_helper import send_td_event
from utils.jsonview import json_view, BadRequest

__author__ = 'katharine'


def _parse_bool(value, default=False):
    if value in (True, False):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        if value in ('1', 'true', 'True'):
            return True
        if value in ('0', 'false', 'False', ''):
            return False
    return default


@login_required
@require_POST
@json_view
def github_push(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    commit_message = request.POST['commit_message']
    task = do_github_push.delay(project.id, commit_message)
    return {'task_id': task.task_id}


@login_required
@require_POST
@json_view
def github_pull(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    force = _parse_bool(request.POST.get('force', '0'))
    task = do_github_pull.delay(project.id, force=force)
    return {'task_id': task.task_id}


@login_required
@require_POST
@json_view
def set_project_repo(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    repo = request.POST['repo']
    branch = request.POST['branch']
    auto_pull = _parse_bool(request.POST['auto_pull'])
    auto_build = _parse_bool(request.POST['auto_build'])
    hook_force = _parse_bool(request.POST.get('hook_force', '0'))

    repo = ide.git.url_to_repo(repo)
    if repo is None:
        raise BadRequest(_("Invalid repo URL."))
    repo = '%s/%s' % repo

    g = ide.git.get_github(request.user)
    try:
        g_repo = g.get_repo(repo)
    except UnknownObjectException:
        return {'exists': False, 'access': False, 'updated': False, 'branch_exists': False}

    # TODO: Validate the branch...give user option to create one?

    # One link per repo at a time, released after commit: otherwise a concurrent link could see this
    # request's new hook before its key is saved, take it for stale and repoint it.
    with redis_client.lock('github_link:{}'.format(repo.lower()), timeout=60, blocking_timeout=30), \
            transaction.atomic():
        if repo != project.github_repo:
            if project.github_hook_uuid:
                try:
                    remove_hooks(g.get_repo(project.github_repo), project.github_hook_uuid)
                except:
                    pass

            # Just clear the repo if none specified.
            if repo == '':
                project.github_repo = None
                project.github_branch = None
                project.github_last_sync = None
                project.github_last_commit = None
                project.github_hook_uuid = None
                project.save()
                return {'exists': True, 'access': True, 'updated': True, 'branch_exists': True}

            if not ide.git.git_verify_tokens(request.user):
                raise BadRequest(_("No GitHub tokens on file."))

            try:
                has_access = ide.git.check_repo_access(request.user, repo)
            except UnknownObjectException:
                return {'exists': False, 'access': False, 'updated': False, 'branch_exists': False}

            if has_access:
                project.github_repo = repo
                project.github_branch = branch
                project.github_last_sync = None
                project.github_last_commit = None
                project.github_hook_uuid = None
            else:
                return {'exists': True, 'access': False, 'updated': False, 'branch_exists': True}

        if branch != project.github_branch:
            project.github_branch = branch

        if auto_pull and project.github_hook_uuid is None:
            # Generate a new hook UUID
            project.github_hook_uuid = uuid.uuid4().hex
            # Set it up
            hook_config = {'url': settings.GITHUB_HOOK_TEMPLATE % {'project': project.id, 'key': project.github_hook_uuid}, 'content_type': 'form'}
            try:
                stale_hook = find_stale_hook(g_repo)
                if stale_hook is not None:
                    try:
                        stale_hook.edit('web', hook_config, events=['push'], active=True)
                    except UnknownObjectException:  # deleted on GitHub meanwhile
                        stale_hook = None
                if stale_hook is None:
                    g_repo.create_hook('web', hook_config, ['push'], True)
            except GithubException as e:
                if e.status == 403:
                    raise BadRequest(_("GitHub denied creating the webhook needed for automatic pulls. Check that you have admin access to the repository and that the linked GitHub app can manage webhooks, or turn off automatic pulls to link the repository."))
                if e.status == 422 and 'more than 20 hooks' in str(e.data):
                    raise BadRequest(_("GitHub refused to add another webhook to this repository (it allows 20 push webhooks). Remove an unused webhook in the repository settings, or turn off automatic pulls to link the repository."))
                raise
        elif not auto_pull:
            if project.github_hook_uuid is not None:
                try:
                    remove_hooks(g_repo, project.github_hook_uuid)
                except:
                    pass
                project.github_hook_uuid = None

        project.github_hook_build = auto_build
        project.github_hook_force = hook_force

        project.save()

    send_td_event('cloudpebble_project_github_linked', data={
        'data': {
            'repo': project.github_repo,
            'branch': project.github_branch
        }
    }, request=request, project=project)

    return {'exists': True, 'access': True, 'updated': True, 'branch_exists': True}


@login_required
@require_POST
@json_view
def create_project_repo(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    repo = request.POST['repo']
    description = request.POST['description']

    try:
        repo = ide.git.create_repo(request.user, repo, description)
    except GithubException as e:
        if e.status == 403:
            raise BadRequest(_("GitHub denied repository creation for this linked account. Create the repository on GitHub first, then paste its URL in GitHub Repo."))
        raise

    project.github_repo = repo.full_name
    project.github_branch = repo.default_branch
    project.github_last_sync = None
    project.github_last_commit = None
    project.save()

    send_td_event('cloudpebble_created_github_repo', data={
        'data': {
            'repo': project.github_repo
        }
    }, request=request, project=project)

    return {"repo": repo.html_url, "branch": repo.default_branch}


_HOOK_URL_RE = re.compile(r'/ide/project/(\d+)/github/push_hook\?key=([0-9a-f]+)$')


def find_stale_hook(repo):
    """Return one of this CloudPebble's push hooks on the repo that no project uses any more
    (project deleted, unlinked or relinked), so linking reuses it instead of piling up hooks
    until GitHub's limit of 20. Hooks of other live projects are never taken."""
    base = settings.GITHUB_HOOK_TEMPLATE.split('/ide/project/', 1)[0]
    for hook in repo.get_hooks():
        url = (hook.config or {}).get('url') or ''
        match = _HOOK_URL_RE.search(url)
        if hook.name != 'web' or not url.startswith(base + '/ide/project/') or not match:
            continue
        if not Project.objects.filter(pk=int(match.group(1)), github_hook_uuid=match.group(2)).exists():
            return hook
    return None


def remove_hooks(repo, s):
    hooks = list(repo.get_hooks())
    for hook in hooks:
        if hook.name != 'web':
            continue
        if s in hook.config['url']:
            hook.delete()

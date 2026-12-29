import base64
import hashlib

__author__ = 'katharine'


def git_sha(content, like=None):
    """Git blob id of content; SHA-256 when `like` (a blob id from the repo) is 64 chars long,
    as in repos using git's SHA-256 object format."""
    if isinstance(content, str):
        content = content.encode('utf-8')
    algo = hashlib.sha256 if like is not None and len(like) == 64 else hashlib.sha1
    return algo(('blob %d\x00' % len(content)).encode('utf-8') + content).hexdigest()


def git_blob(repo, sha):
    return base64.b64decode(repo.get_git_blob(sha).content)

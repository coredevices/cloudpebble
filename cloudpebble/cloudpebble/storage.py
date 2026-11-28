import hashlib

from django.conf import settings
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


class VersionedStaticFilesStorage(StaticFilesStorage):
    """Append ?v=<content hash> to every {% static %} URL.

    Static files are served under fixed names and cached by Cloudflare and
    browsers for hours, so a deploy otherwise keeps serving the old CSS/JS.
    The hash changes only when a file's contents do.
    """
    _versions = {}

    def url(self, name):
        url = super().url(name)
        if not name:
            return url
        version = None if settings.DEBUG else self._versions.get(name)
        if not version:
            version = self._content_hash(name)
            if version:
                self._versions[name] = version
        return '%s?v=%s' % (url, version) if version else url

    def _content_hash(self, name):
        # Collected copy in production; the app's own copy before collectstatic.
        # A file we can't find or read gets no version rather than a 500.
        try:
            path = self.path(name) if self.exists(name) else finders.find(name)
            if not path:
                return ''
            digest = hashlib.md5()
            with open(path, 'rb') as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    digest.update(chunk)
        except Exception:
            return ''
        return digest.hexdigest()[:12]

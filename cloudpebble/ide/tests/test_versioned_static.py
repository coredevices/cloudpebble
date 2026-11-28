from django.templatetags.static import static
from django.test import SimpleTestCase, override_settings

from cloudpebble.storage import VersionedStaticFilesStorage


@override_settings(DEBUG=False)
class VersionedStaticTest(SimpleTestCase):
    def setUp(self):
        VersionedStaticFilesStorage._versions.clear()

    def test_existing_file_gets_content_hash(self):
        url = static('ide/css/ide.css')
        self.assertRegex(url, r'^/static/ide/css/ide\.css\?v=[0-9a-f]{12}$')

    def test_missing_file_is_left_alone(self):
        self.assertEqual(static('ide/does-not-exist.css'), '/static/ide/does-not-exist.css')


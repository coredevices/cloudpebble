from types import SimpleNamespace

from django.test import SimpleTestCase

from ide.utils.sdk.manifest import generate_native_resource_dict


def _resource(pk, name):
    ident = SimpleNamespace(resource_id=name, character_regex=None, tracking=None, memory_format=None,
                            storage_format=None, space_optimisation=None, compatibility=None, target_platforms=None)
    return SimpleNamespace(id=pk, kind='bitmap', root_path='images/%s.png' % name.lower(), is_menu_icon=False,
                           get_identifiers=lambda: [ident])


class TestManifestResourceOrder(SimpleTestCase):
    def test_media_in_creation_order(self):
        # Alloy loads resources by number (Poco.PebbleBitmap(1)), so media order must not depend on
        # DB row order; the IDE numbers them by id too (resources.js resource_numbers).
        project = SimpleNamespace(project_type='alloy')
        media = generate_native_resource_dict(project, [_resource(7, 'LATER'), _resource(3, 'FIRST')])['media']
        self.assertEqual([m['name'] for m in media], ['FIRST', 'LATER'])

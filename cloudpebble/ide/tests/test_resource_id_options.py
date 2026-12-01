from django.test import SimpleTestCase

from ide.api.resource import decode_resource_id_options
from utils.jsonview import BadRequest


class TestDecodeResourceIdOptions(SimpleTestCase):
    def test_missing_id_is_bad_request(self):
        # The client used to drop 'id' (undefined) when the edit pane was hidden: 500 KeyError.
        with self.assertRaises(BadRequest):
            decode_resource_id_options({'target_platforms': None})

    def test_empty_id_is_bad_request(self):
        with self.assertRaises(BadRequest):
            decode_resource_id_options({'id': ''})

    def test_valid_id(self):
        self.assertEqual(decode_resource_id_options({'id': 'IMAGE_LOGO'})['resource_id'], 'IMAGE_LOGO')

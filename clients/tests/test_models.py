from django.test import TestCase

from clients.tests.factories import ClientFactory


class ClientModelTests(TestCase):
    def test_client_code_is_auto_generated(self):
        client = ClientFactory()
        self.assertTrue(client.client_code.startswith("CLI-"))

    def test_display_name_falls_back_to_client_code(self):
        client = ClientFactory(company_name="")
        self.assertEqual(str(client), client.client_code)
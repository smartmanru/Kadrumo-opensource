import unittest
from access import capabilities


class Access(unittest.TestCase):
    def test_guest(self):
        guest = capabilities(authenticated=False)
        self.assertTrue(guest["localLibrary"])
        self.assertFalse(guest["sync"] or guest["shareLists"])

    def test_account(self):
        account = capabilities(authenticated=True)
        self.assertTrue(account["sync"] and account["shareLists"])

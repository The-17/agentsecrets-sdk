import os
import sys
import unittest
import warnings

sys.path.insert(0, '/home/theapiartist/work/agentsecrets-sdk/src')
from agentsecrets.config import Settings


class TestDualEngineRouting(unittest.TestCase):
    def setUp(self):
        self.orig_use_cloud = os.environ.get('AGENTSECRETS_USE_CLOUD')
        self.orig_mode = os.environ.get('AGENTSECRETS_MODE')
        self.orig_token = os.environ.get('AGENTSECRETS_TOKEN')
        self.orig_agent_token = os.environ.get('AS_AGENT_TOKEN')

    def tearDown(self):
        if self.orig_use_cloud is not None:
            os.environ['AGENTSECRETS_USE_CLOUD'] = self.orig_use_cloud
        else:
            os.environ.pop('AGENTSECRETS_USE_CLOUD', None)

        if self.orig_mode is not None:
            os.environ['AGENTSECRETS_MODE'] = self.orig_mode
        else:
            os.environ.pop('AGENTSECRETS_MODE', None)

        if self.orig_token is not None:
            os.environ['AGENTSECRETS_TOKEN'] = self.orig_token
        else:
            os.environ.pop('AGENTSECRETS_TOKEN', None)

        if self.orig_agent_token is not None:
            os.environ['AS_AGENT_TOKEN'] = self.orig_agent_token
        else:
            os.environ.pop('AS_AGENT_TOKEN', None)

    def test_routing_defaults(self):
        os.environ.pop('AGENTSECRETS_USE_CLOUD', None)
        os.environ.pop('AGENTSECRETS_MODE', None)
        os.environ.pop('AGENTSECRETS_TOKEN', None)
        os.environ.pop('AS_AGENT_TOKEN', None)
        s = Settings()
        self.assertEqual(s.mode, 'local')
        self.assertFalse(s.use_cloud)

    def test_routing_env_flag_true(self):
        os.environ['AGENTSECRETS_USE_CLOUD'] = 'true'
        s = Settings()
        self.assertEqual(s.mode, 'cloud')
        self.assertTrue(s.use_cloud)

    def test_routing_env_flag_false(self):
        os.environ['AGENTSECRETS_USE_CLOUD'] = 'false'
        os.environ.pop('AGENTSECRETS_TOKEN', None)
        os.environ.pop('AS_AGENT_TOKEN', None)
        s = Settings()
        self.assertEqual(s.mode, 'local')
        self.assertFalse(s.use_cloud)

    def test_routing_token_does_not_select_cloud(self):
        """A workload token alone must not move the SDK onto a billed path.

        Token presence is the CLI router's lowest fallback, and only the CLI can
        apply it (it also reads project and global mode). The SDK stays local
        unless the caller explicitly asked for cloud.
        """
        os.environ.pop('AGENTSECRETS_USE_CLOUD', None)
        os.environ.pop('AGENTSECRETS_MODE', None)
        os.environ['AGENTSECRETS_TOKEN'] = 'agt_prod_test_9988'
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            s = Settings()
        self.assertTrue(any('stays local' in str(w.message) for w in caught))
        self.assertEqual(s.mode, 'local')
        self.assertFalse(s.use_cloud)
        self.assertIsNone(s.explicit_mode)
        self.assertEqual(s.token, 'agt_prod_test_9988')

    def test_routing_env_mode_wins(self):
        os.environ.pop('AGENTSECRETS_USE_CLOUD', None)
        os.environ['AGENTSECRETS_MODE'] = 'cloud'
        s = Settings()
        self.assertEqual(s.mode, 'cloud')
        self.assertEqual(s.explicit_mode, 'cloud')

    def test_routing_conflicting_env_fails_closed(self):
        os.environ['AGENTSECRETS_MODE'] = 'local'
        os.environ['AGENTSECRETS_USE_CLOUD'] = 'true'
        with self.assertRaises(ValueError):
            Settings()

    def test_programmatic_override(self):
        s = Settings()
        s.mode = 'cloud'
        self.assertEqual(s.mode, 'cloud')
        self.assertTrue(s.use_cloud)

        s.use_cloud = False
        self.assertEqual(s.mode, 'local')
        self.assertFalse(s.use_cloud)


if __name__ == '__main__':
    unittest.main()

import unittest
from unittest import mock

from lab_actions import SUPPORTED_ACTIONS, ActionError, ActionPerformer
from lab_storage import TmpfsDestination


class ActionPerformerTest(unittest.TestCase):
    def setUp(self):
        self.toxiproxy = mock.Mock()
        self.destination = mock.Mock(spec=TmpfsDestination)

    def performer(self, destination=None):
        return ActionPerformer(self.toxiproxy, "peers", destination or self.destination)

    def test_link_down_disables_the_proxy_and_link_up_enables_it(self):
        performer = self.performer()
        performer.perform({"kind": "linkDown"})
        performer.perform({"kind": "linkUp"})

        self.assertEqual(self.toxiproxy.set_enabled.call_args_list, [mock.call("peers", False), mock.call("peers", True)])

    def test_limit_free_space_passes_the_free_bytes_to_the_destination(self):
        self.performer().perform({"kind": "limitFreeSpace", "freeBytes": 4096})

        self.destination.limit_free_space.assert_called_once_with(4096)

    def test_limit_free_space_without_a_size_leaves_no_free_space(self):
        self.performer().perform({"kind": "limitFreeSpace"})

        self.destination.limit_free_space.assert_called_once_with(0)

    def test_release_free_space_restores_the_destination(self):
        self.performer().perform({"kind": "releaseFreeSpace"})

        self.destination.release_free_space.assert_called_once_with()

    def test_a_storage_action_on_another_kind_of_destination_is_an_error(self):
        with self.assertRaises(ActionError):
            self.performer(mock.Mock()).perform({"kind": "limitFreeSpace"})

    def test_the_supported_actions_are_the_ones_the_performer_handles(self):
        self.assertEqual(SUPPORTED_ACTIONS, {"linkDown", "linkUp", "limitFreeSpace", "releaseFreeSpace"})

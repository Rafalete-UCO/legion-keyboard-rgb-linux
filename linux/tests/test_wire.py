import unittest

from legion_kbd_rgb.wire import Framer, message, read_string, string, uint


class FramerTest(unittest.TestCase):
    def test_a_message_split_across_reads_comes_out_once_whole(self):
        data = message(2, 0, uint(7) + string("wl_seat") + uint(1)) + message(3, 0, uint(0))
        framer = Framer()
        first = list(framer.feed(data[:13]))
        rest = list(framer.feed(data[13:]))
        self.assertEqual(first, [])
        self.assertEqual([(obj, opcode) for obj, opcode, _ in rest], [(2, 0), (3, 0)])
        self.assertEqual(read_string(rest[0][2], 4), "wl_seat")

    def test_a_size_below_the_header_is_a_protocol_error(self):
        with self.assertRaises(ConnectionError):
            list(Framer().feed(uint(1, 4 << 16)))


if __name__ == "__main__":
    unittest.main()

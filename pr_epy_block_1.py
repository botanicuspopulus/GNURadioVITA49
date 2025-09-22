"""
Embedded Python Blocks:

Each time this file is saved, GRC will instantiate the first class it finds
to get ports and parameters of your block. The arguments to __init__  will
be the parameters. All of them are required to have default values!
"""

import struct

import numpy as np
from gnuradio import gr


class blk(
    gr.basic_block
):  # other base classes are basic_block, decim_block, interp_block
    """Embedded Python Block example - a simple multiply const"""

    def __init__(self):  # only default arguments here
        """arguments to this function show up as parameters in GRC"""
        gr.basic_block.__init__(
            self,
            name="VITA49 Signal Data Decoder",  # will show up in GRC
            in_sig=[np.uint8],
            out_sig=[np.complex64],
        )
        # if an attribute with the same name as a parameter is found,
        # a callback is registered (properties work, too).
        self.buffer = bytearray()
        self.pending = np.empty(0, dtype=np.complex64)

    @staticmethod
    def _need(total_len, off, n):
        return (off + n) <= total_len

    def _decode_packet(self, pkt):
        total_len = len(pkt)
        if total_len < 4:
            return None, 0

        off = 0

        w0 = struct.unpack(">I", pkt[off : off + 4])[0]
        off += 4

        size_words = w0 & 0xFFFF
        pkt_len = size_words * 4
        if total_len < pkt_len:
            return None, 0

        c_flag = (w0 >> 27) & 0x1
        t_flag = (w0 >> 26) & 0x1
        tsi = (w0 >> 22) & 0x3
        tsf = (w0 >> 20) & 0x3

        if not self._need(pkt_len, off, 4):
            return None, pkt_len

        stream_id = struct.unpack(">I", pkt[off : off + 4])[0]
        off += 4

        if c_flag:
            if not self._need(pkt_len, off, 8):
                return None, pkt_len

            off += 8

        if tsi != 0:
            if not self._need(pkt_len, off, 4):
                return None, pkt_len

            off += 4

        if tsf != 0:
            if not self._need(pkt_len, off, 4):
                return None, pkt_len

            off += 4

        trailer_bytes = 4 if t_flag else 0
        if off > pkt_len - trailer_bytes:
            return None, pkt_len

        payload = pkt[off : pkt_len - trailer_bytes]

        usable = len(payload) - (len(payload) % 8)
        if usable <= 0:
            return np.empty(0, dtype=np.complex64), pkt_len

        pay = memoryview(payload)[:usable]

        f32 = np.frombuffer(pay, dtype=">f4")
        if (f32.size % 2) != 0:
            f32 = f32[: f32.size - 1]

        I = f32[0::2]
        Q = f32[1::2]
        samples = (I + 1j * Q).astype(np.complex64, copy=False)

        return samples, pkt_len

    def general_work(self, input_items, output_items):
        in_bytes = input_items[0]
        self.buffer.extend(bytes(in_bytes))

        self.consume(0, len(in_bytes))

        out = output_items[0]
        out_cap = len(out)
        produced = 0

        if self.pending.size:
            n = min(out_cap, self.pending.size)
            out[:n] = self.pending[:n]
            produced += n
            out_cap -= n

            if n < self.pending.size:
                self.pending = self.pending[n:]
                return produced
            else:
                self.pending = np.empty(0, dtype=np.complex64)

        iter_guard = 0
        while out_cap > 0 and iter_guard < 1024:
            iter_guard += 1

            if len(self.buffer) < 4:
                break

            w0 = struct.unpack(">I", self.buffer[0:4])[0]
            size_words = w0 & 0xFFFF
            pkt_len = size_words * 4

            if len(self.buffer) < pkt_len:
                break

            pkt = bytes(self.buffer[:pkt_len])
            self.bufffer = self.buffer[pkt_len:]

            samples, consumed_len = self._decode_packet(pkt)
            if samples is None:
                continue

            if samples.size == 0:
                continue

            n = min(out_cap, samples.size)
            out[produced : produced + n] = samples[:n]
            produced += n
            out_cap -= n
            if n < samples.size:
                self.pending = samples[n:]
                break

        return produced

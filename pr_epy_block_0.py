"""
Embedded Python Blocks:

Each time this file is saved, GRC will instantiate the first class it finds
to get ports and parameters of your block. The arguments to __init__  will
be the parameters. All of them are required to have default values!
"""

import struct
import time

import numpy as np
from gnuradio import gr


class blk(
    gr.sync_block
):  # other base classes are basic_block, decim_block, interp_block
    """Embedded Python Block example - a simple multiply const"""

    def __init__(
        self, streamd_id=1, class_id=0, packet_size=1024, sample_rate=1e6, rf_freq=100e6
    ):  # only default arguments here
        """arguments to this function show up as parameters in GRC"""
        gr.sync_block.__init__(
            self,
            name="VITA49 Signal Data Packet Generator",  # will show up in GRC
            in_sig=[np.complex64],
            out_sig=[np.uint8],
        )
        # if an attribute with the same name as a parameter is found,
        # a callback is registered (properties work, too).
        self.streamd_id = streamd_id & 0xFFFFFFFF
        self.class_id = class_id & 0xFFFFFFFFFFFFFFFF
        self.packet_size = packet_size
        self.sample_rate = sample_rate
        self.rf_freq = rf_freq
        self.packet_count = 0
        self.buffer = []

        self.PACKET_TYPE_SIGNAL_DATA = 1
        self.HEADER_SIZE = 28

    def encode_header(self, payload_len):
        total_size = (self.HEADER_SIZE + payload_len + 3) // 4

        packet_info = 0
        packet_info |= 1 << 31  # P bit (Packet)
        packet_info |= 1 << 30  # C bit (Class ID present)
        packet_info |= 1 << 29  # X bit (reserved)
        packet_info |= self.PACKET_TYPE_SIGNAL_DATA << 24  # Packet type (4 bits))
        packet_info |= 0 << 23  # E bit (no envelope tracking)
        packet_info |= 1 << 22  # Stream ID present
        packet_info |= 1 << 21  # Integer Timestamp present)
        packet_info |= 1 << 20  # Fractional timestamp present)
        packet_info |= total_size & 0xFFFF

        stream_id = self.streamd_id
        class_id_high = (self.class_id >> 32) & 0xFFFFFFFF
        class_id_low = self.class_id & 0xFFFFFFFF

        current_timestamp = time.time()
        ts_int = int(current_timestamp)
        ts_frac = int((current_timestamp - ts_int) * (1 << 32))

        header = struct.pack(
            ">IIIIIII",
            packet_info,
            stream_id,
            class_id_high,
            class_id_low,
            ts_int,
            ts_frac,
            self.packet_count << 28,
        )

        return header

    def work(self, input_items, output_items):
        samples = input_items[0]

        self.buffer.extend(samples)

        output_data = []

        while len(self.buffer) >= self.packet_size:
            packet_samples = self.buffer[: self.packet_size]
            self.buffer = self.buffer[self.packet_size :]

            payload = bytearray()

            for sample in packet_samples:
                payload.extend(struct.pack(">ff", sample.real, sample.imag))

            while len(payload) % 4 != 0:
                payload.append(0)

            header = self.encode_header(len(payload))
            packet = header + payload

            output_data.extend(packet)

        n_output = min(len(output_data), len(output_items[0]))
        output_items[0][:n_output] = output_data[:n_output]

        return n_output

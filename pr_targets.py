# this module will be imported in the into your flowgraph
def calculate_target_taps(targets, fs, fc):
    import numpy as np

    c = 3e8
    lambda_c = c / fc

    x = targets[:, 0]
    y = targets[:, 1]
    v_r = targets[:, 2]

    ranges = np.sqrt(x**2 + y**2)
    delay_s = 2 * ranges / c
    delay_samples = np.round(delay_s * fs).astype(int)
    doppler_hz = 2 * v_r / lambda_c
    phases = 2 * np.pi * doppler_hz / fs

    max_delay = delay_samples.max()
    taps = np.zeros(max_delay + 1, dtype=complex)
    taps[delay_samples] = np.exp(1j * phases)

    return taps

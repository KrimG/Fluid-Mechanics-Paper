function y = butter_zero_phase(x, order, cutoff_hz, fs_hz)
%BUTTER_ZERO_PHASE  D1 Butterworth low-pass, zero-phase (REQUIRES Signal Processing Toolbox: butter, filtfilt).
%   scipy.sosfiltfilt (odd padding, scipy padlen) and MATLAB filtfilt use different edge padding, so agreement
%   with Python is expected only away from the record edges. This is a documented limitation, not hidden.
[z,pp,k] = butter(order, cutoff_hz/(fs_hz/2), 'low'); [sos,g] = zp2sos(z,pp,k);
y = filtfilt(sos, g, x);
end

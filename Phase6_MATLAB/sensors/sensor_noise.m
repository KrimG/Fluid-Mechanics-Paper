function n = sensor_noise(count, std_Pa, seed)
%SENSOR_NOISE  Seeded white Gaussian noise using MATLAB's RNG (NOT bit-identical to numpy). Statistical equivalence only.
s = rng; rng(seed,'twister'); n = randn(count,1)*std_Pa; rng(s);
end

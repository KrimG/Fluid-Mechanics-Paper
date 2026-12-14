function validate_parameters(p)
%VALIDATE_PARAMETERS  Port of HydraulicParameters.validate().
if p.N < 4, error('pipeflow:param','N must be >= 4'); end
if abs(p.courant-1.0) > 1e-12, error('pipeflow:param','Courant number must be exactly 1'); end
if p.leak_enabled && ~(p.j_leak>=1 && p.j_leak<=p.N-1)
    error('pipeflow:param','leak must sit at an interior node (1..N-1)');
end
if p.H_end <= p.H_ext, error('pipeflow:param','H_end must exceed H_ext for outflow through the valve'); end
end

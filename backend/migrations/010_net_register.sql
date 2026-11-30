CREATE TABLE interception_nets (
    code text PRIMARY KEY,
    reach_name text NOT NULL,
    span_cm integer NOT NULL CHECK (span_cm BETWEEN 20 AND 2000),
    service_limit_kg numeric(8,2) NOT NULL CHECK (service_limit_kg > 0)
);

CREATE TABLE patrols (
    net text NOT NULL REFERENCES interception_nets(code),
    patrol_on date NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('checked','closed')),
    caught_kg numeric(8,2),
    field_note text NOT NULL,
    PRIMARY KEY (net,patrol_on),
    CHECK ((outcome='checked' AND caught_kg IS NOT NULL AND caught_kg >= 0)
        OR (outcome='closed' AND caught_kg IS NULL))
);

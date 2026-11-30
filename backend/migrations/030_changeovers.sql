CREATE TABLE spare_curtains (
    code text PRIMARY KEY,
    span_cm integer NOT NULL CHECK (span_cm BETWEEN 20 AND 2000),
    inspected_at date NOT NULL,
    stage text NOT NULL DEFAULT 'ready' CHECK (stage IN ('ready','reserved','mounted'))
);

CREATE TABLE shift_teams (
    code text PRIMARY KEY,
    on_duty date NOT NULL,
    max_shifts integer NOT NULL CHECK (max_shifts BETWEEN 1 AND 4)
);

CREATE TABLE changeovers (
    id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    forecast bigint NOT NULL REFERENCES load_forecasts(id),
    net text NOT NULL REFERENCES interception_nets(code),
    spare text NOT NULL REFERENCES spare_curtains(code),
    team text NOT NULL REFERENCES shift_teams(code),
    scheduled_on date NOT NULL,
    stage text NOT NULL DEFAULT 'booked'
        CHECK (stage IN ('booked','in_field','completed','cancelled')),
    assigned_by text NOT NULL
);

CREATE UNIQUE INDEX one_open_changeover_per_net ON changeovers(net)
WHERE stage IN ('booked','in_field');
CREATE UNIQUE INDEX one_reserved_or_mounted_spare ON changeovers(spare)
WHERE stage IN ('booked','in_field','completed');

CREATE TABLE changeover_receipts (
    changeover bigint PRIMARY KEY REFERENCES changeovers(id),
    removed_bag text UNIQUE NOT NULL,
    actual_caught_kg numeric(8,2) NOT NULL CHECK (actual_caught_kg >= 0),
    operator_name text NOT NULL,
    checked_by text NOT NULL,
    signed_at timestamptz NOT NULL DEFAULT now(),
    CHECK (operator_name <> checked_by)
);

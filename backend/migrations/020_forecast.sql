CREATE TABLE load_forecasts (
    id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    net text NOT NULL REFERENCES interception_nets(code),
    through_on date NOT NULL,
    days integer NOT NULL CHECK (days BETWEEN 10 AND 45),
    horizon_days integer NOT NULL CHECK (horizon_days BETWEEN 1 AND 14),
    days_with_catch integer NOT NULL CHECK (days_with_catch BETWEEN 0 AND days),
    expected_kg numeric(10,3) NOT NULL CHECK (expected_kg >= 0),
    alpha numeric(4,3) NOT NULL CHECK (alpha > 0 AND alpha < 1),
    sample_hash char(64) NOT NULL,
    UNIQUE (net,through_on,days,horizon_days,alpha,sample_hash)
);

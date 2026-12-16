ALTER TABLE events
    ADD COLUMN IF NOT EXISTS result_unit text,
    ADD COLUMN IF NOT EXISTS result_lower_is_better boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS result_step numeric(8,2),
    ADD COLUMN IF NOT EXISTS result_min numeric(8,2),
    ADD COLUMN IF NOT EXISTS result_max numeric(8,2);

INSERT INTO events (event, title, description, location) VALUES
    ('plank', 'Планка', 'Удержание планки на время.', 'Спортивный зал'),
    ('chess', 'Шахматы', 'Шахматный турнир. В таблицу вносятся итоговые очки из протокола.', 'Кабинет шахмат')
ON CONFLICT (event) DO NOTHING;

UPDATE events AS event
SET result_unit = rules.unit, result_lower_is_better = rules.lower_is_better,
    result_step = rules.step, result_min = rules.minimum, result_max = rules.maximum
FROM (VALUES
    ('running', 'с', true, 0.01, 0.01, 86400),
    ('pullups', 'повт.', false, 1, 0, 999),
    ('pushups', 'повт.', false, 1, 0, 999),
    ('flexibility', 'см', false, 0.1, 0, 100),
    ('jumps', 'см', false, 0.1, 0.1, 1000),
    ('plank', 'с', false, 0.01, 0.01, 36000),
    ('chess', 'очк.', false, 0.5, 0, 100)
) AS rules(code, unit, lower_is_better, step, minimum, maximum)
WHERE event.event = rules.code AND event.result_unit IS NULL;

CREATE TABLE IF NOT EXISTS results (
    participant_id integer PRIMARY KEY REFERENCES participants(id) ON DELETE CASCADE,
    value numeric(8,2) NOT NULL CHECK (value >= 0 AND value <= 999999)
);

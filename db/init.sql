-- Начальная структура и демонстрационные данные фестиваля.
CREATE TABLE public.events (
    event varchar(50) PRIMARY KEY,
    title varchar(200) NOT NULL,
    description text NOT NULL,
    location varchar(200) NOT NULL
);

CREATE TABLE public.participants (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(200) NOT NULL CHECK (length(trim(name)) > 0),
    discipline varchar(50) NOT NULL REFERENCES public.events(event)
);

INSERT INTO public.events (event, title, description, location) VALUES
    ('running', 'Бег на 3 километра', 'Соревнование по бегу на длинную дистанцию', 'Школьный стадион'),
    ('pushups', 'Отжимания', 'Соревнование по отжиманиям', 'Спортивный зал'),
    ('pullups', 'Подтягивания', 'Соревнование по подтягиваниям', 'Спортивный зал'),
    ('flexibility', 'Гибкость', 'Соревнование по растяжке', 'Спортивный зал'),
    ('jumps', 'Прыжки в длину', 'Соревнование по прыжкам', 'Школьный стадион');

INSERT INTO public.participants (id, name, discipline) OVERRIDING SYSTEM VALUE VALUES
    (1, 'Иванов Александр Сергеевич', 'running'),
    (3, 'Севрюков Александр Геннадьевич', 'pushups'),
    (4, 'Чикенбургеров Артём Сергеевич', 'flexibility');

SELECT setval('public.participants_id_seq', 4);

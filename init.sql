-- Очистка (если таблицы уже есть)
DROP TABLE IF EXISTS rule_consequents;
DROP TABLE IF EXISTS rule_antecedents;
DROP TABLE IF EXISTS rules;
DROP TABLE IF EXISTS fuzzy_terms;
DROP TABLE IF EXISTS variables;

-- 1. Таблица переменных (Концепты онтологии)
-- Тип: 'input' (Температура, Нагрузка) или 'output' (Мощность охлаждения)
CREATE TABLE variables (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    min_val DOUBLE PRECISION,
    max_val DOUBLE PRECISION,
    var_type VARCHAR(10) CHECK (var_type IN ('input', 'output'))
);

-- 2. Таблица нечетких термов (Лингвистические значения)
-- Используем треугольную функцию принадлежности (a, b, c)
CREATE TABLE fuzzy_terms (
    id SERIAL PRIMARY KEY,
    variable_id INTEGER REFERENCES variables(id),
    term_name VARCHAR(50), -- например "Low", "High"
    a DOUBLE PRECISION, -- левая точка
    b DOUBLE PRECISION, -- пик
    c DOUBLE PRECISION  -- правая точка
);

-- 3. Таблица правил
CREATE TABLE rules (
    id SERIAL PRIMARY KEY,
    description TEXT
);

-- 4. Антецеденты (Условия IF)
CREATE TABLE rule_antecedents (
    rule_id INTEGER REFERENCES rules(id),
    variable_id INTEGER REFERENCES variables(id),
    term_id INTEGER REFERENCES fuzzy_terms(id)
);

-- 5. Консеквенты (Действия THEN)
CREATE TABLE rule_consequents (
    rule_id INTEGER REFERENCES rules(id),
    variable_id INTEGER REFERENCES variables(id),
    term_id INTEGER REFERENCES fuzzy_terms(id)
);

-- === ЗАПОЛНЕНИЕ БАЗЫ ЗНАНИЙ (ОНТОЛОГИЯ И ПРАВИЛА) ===

-- Переменные
INSERT INTO variables (name, min_val, max_val, var_type) VALUES
('Temperature', 10, 40, 'input'),  -- Температура в градусах (вход)
('ServerLoad', 0, 100, 'input'),   -- Нагрузка серверов % (вход)
('CoolingPower', 0, 100, 'output'); -- Мощность кондиционера % (выход)

-- Термы для Температуры
-- Cold: 10-18, Optimal: 18-24, Hot: 24-40
INSERT INTO fuzzy_terms (variable_id, term_name, a, b, c) VALUES
(1, 'Cold', 10, 10, 20),
(1, 'Optimal', 18, 22, 26),
(1, 'Hot', 24, 40, 40);

-- Термы для Нагрузки Сервера
-- Low: 0-30, Medium: 20-70, High: 60-100
INSERT INTO fuzzy_terms (variable_id, term_name, a, b, c) VALUES
(2, 'Low', 0, 0, 40),
(2, 'Medium', 30, 50, 70),
(2, 'High', 60, 100, 100);

-- Термы для Охлаждения (Управление)
-- Off: 0, Low: 30, Medium: 60, Max: 100
INSERT INTO fuzzy_terms (variable_id, term_name, a, b, c) VALUES
(3, 'Minimal', 0, 0, 30),
(3, 'Medium', 20, 50, 80),
(3, 'Maximal', 70, 100, 100);

-- Правила (База знаний)
-- Правило 1: Если Температура Холодная -> Охлаждение Минимальное
INSERT INTO rules (description) VALUES ('Cold Temp -> Min Cooling');
INSERT INTO rule_antecedents (rule_id, variable_id, term_id) VALUES (1, 1, 1); -- Temp is Cold
INSERT INTO rule_consequents (rule_id, variable_id, term_id) VALUES (1, 3, 7); -- Cool is Minimal

-- Правило 2: Если Температура Оптимальная И Нагрузка Низкая -> Охлаждение Минимальное
INSERT INTO rules (description) VALUES ('Opt Temp + Low Load -> Min Cooling');
INSERT INTO rule_antecedents (rule_id, variable_id, term_id) VALUES (2, 1, 2), (2, 2, 4);
INSERT INTO rule_consequents (rule_id, variable_id, term_id) VALUES (2, 3, 7);

-- Правило 3: Если Температура Оптимальная И Нагрузка Высокая -> Охлаждение Среднее
INSERT INTO rules (description) VALUES ('Opt Temp + High Load -> Med Cooling');
INSERT INTO rule_antecedents (rule_id, variable_id, term_id) VALUES (3, 1, 2), (3, 2, 6);
INSERT INTO rule_consequents (rule_id, variable_id, term_id) VALUES (3, 3, 8);

-- Правило 4: Если Температура Горячая -> Охлаждение Максимальное
INSERT INTO rules (description) VALUES ('Hot Temp -> Max Cooling');
INSERT INTO rule_antecedents (rule_id, variable_id, term_id) VALUES (4, 1, 3);
INSERT INTO rule_consequents (rule_id, variable_id, term_id) VALUES (4, 3, 9);
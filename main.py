import psycopg2
import numpy as np
import time
import matplotlib

matplotlib.use('TkAgg')
import matplotlib.pyplot as plt

# --- НАСТРОЙКИ БД ---
DB_PARAMS = {
    'dbname': 'MLlab3',
    'user': 'postgres',
    'password': '1234',
    'host': 'localhost',
    'port': 5432
}


# --- КЛАССЫ НЕЧЕТКОЙ ЛОГИКИ (без изменений) ---
class FuzzySet:
    def __init__(self, name, a, b, c):
        self.name, self.a, self.b, self.c = name, a, b, c

    def membership(self, x):
        if x <= self.a or x >= self.c:
            return 0.0
        elif x == self.b:
            return 1.0
        elif self.a < x < self.b:
            return (x - self.a) / (self.b - self.a)
        else:
            return (self.c - x) / (self.c - self.b)


class Rule:
    def __init__(self, description):
        self.description = description
        self.antecedents = []
        self.consequents = []


class KnowledgeBase:
    def __init__(self, db_config):
        self.conn = psycopg2.connect(**db_config)
        self.variables = {}
        self.rules = []
        self._load_data()

    def _load_data(self):
        cur = self.conn.cursor()
        cur.execute("SELECT id, name, min_val, max_val FROM variables")
        var_map = {}
        for vid, name, min_v, max_v in cur.fetchall():
            self.variables[name] = {'min': min_v, 'max': max_v, 'sets': {}}
            var_map[vid] = name

        cur.execute("SELECT variable_id, term_name, a, b, c, id FROM fuzzy_terms")
        term_map = {}
        for vid, tname, a, b, c, tid in cur.fetchall():
            var_name = var_map[vid]
            f_set = FuzzySet(tname, a, b, c)
            self.variables[var_name]['sets'][tname] = f_set
            term_map[tid] = f_set

        cur.execute("SELECT id, description FROM rules")
        rules_raw = cur.fetchall()
        for rid, desc in rules_raw:
            new_rule = Rule(desc)
            cur.execute("SELECT variable_id, term_id FROM rule_antecedents WHERE rule_id=%s", (rid,))
            for vid, tid in cur.fetchall():
                new_rule.antecedents.append((var_map[vid], term_map[tid]))
            cur.execute("SELECT variable_id, term_id FROM rule_consequents WHERE rule_id=%s", (rid,))
            for vid, tid in cur.fetchall():
                new_rule.consequents.append((var_map[vid], term_map[tid]))
            self.rules.append(new_rule)
        cur.close()
        print(f"База знаний загружена: {len(self.rules)} правил.")


class InferenceEngine:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def compute(self, inputs):
        rule_activations = []
        for rule in self.kb.rules:
            degrees = []
            for var_name, fuzzy_set in rule.antecedents:
                val = inputs.get(var_name)
                if val is not None:
                    degrees.append(fuzzy_set.membership(val))
            if degrees:
                activation = min(degrees)
                if activation > 0:
                    rule_activations.append((activation, rule.consequents))

        outputs = {}
        out_var = 'HeaterPower'  # Имя выходной переменной в БД
        if out_var in self.kb.variables:
            min_v = self.kb.variables[out_var]['min']
            max_v = self.kb.variables[out_var]['max']
            x_points = np.linspace(min_v, max_v, 50)
            numerator = 0.0
            denominator = 0.0

            for x in x_points:
                agg_mu = 0.0
                for activation, consequents in rule_activations:
                    for c_var, c_set in consequents:
                        if c_var == out_var:
                            mu = min(activation, c_set.membership(x))
                            agg_mu = max(agg_mu, mu)
                numerator += x * agg_mu
                denominator += agg_mu

            outputs[out_var] = numerator / denominator if denominator != 0 else 0
        return outputs


# --- СИМУЛЯТОР ОФИСА ---
class OfficeSimulator:
    def __init__(self):
        self.temperature = 15.0  # Утром в офисе прохладно
        self.inertia = 0.2

    def step(self, heater_power, people_count):
        """
        Физика отопления:
        Улица (Winter) = 5 градусов.
        Батарея (Heater) = греет.
        Люди = греют (немного).
        Стены = охлаждают (теплопотери).
        """
        ambient_temp = 5.0  # Холодная улица

        # Коэффициенты
        heater_coeff = 0.3  # Батарея мощная
        people_coeff = 0.05  # Люди надышали
        loss_coeff = 0.1  # Окна плохие, дует

        # Приток тепла
        heat_in = (heater_power * heater_coeff) + (people_count * people_coeff)

        # Потери тепла (чем теплее внутри, тем быстрее остывает)
        heat_loss = (self.temperature - ambient_temp) * loss_coeff

        delta = (heat_in - heat_loss) * self.inertia
        self.temperature += delta

        return self.temperature


# --- ГРАФИКИ ---
def init_plots():
    plt.ion()
    fig, (ax_temp, ax_peop, ax_heat) = plt.subplots(3, 1, figsize=(8, 10), sharex=True)
    plt.subplots_adjust(hspace=0.4)

    # 1. Температура
    ax_temp.set_title("Температура в офисе (°C)")
    ax_temp.set_ylabel("°C")
    ax_temp.set_ylim(10, 30)
    ax_temp.grid(True)
    line_temp, = ax_temp.plot([], [], 'r-', linewidth=2, label='Temp')
    ax_temp.axhline(y=21, color='g', linestyle='--', alpha=0.5, label='Comfort (21°C)')
    ax_temp.legend(loc='upper left')

    # 2. Люди
    ax_peop.set_title("Количество людей (чел)")
    ax_peop.set_ylabel("Чел")
    ax_peop.set_ylim(0, 20)
    ax_peop.grid(True)
    line_peop, = ax_peop.plot([], [], 'orange', linewidth=2)
    ax_peop.fill_between([], [], color='orange', alpha=0.2)

    # 3. Батарея
    ax_heat.set_title("Мощность батареи (%) - Управление")
    ax_heat.set_xlabel("Время (такты)")
    ax_heat.set_ylabel("%")
    ax_heat.set_ylim(-5, 105)
    ax_heat.grid(True)
    line_heat, = ax_heat.plot([], [], 'b-', linewidth=2)
    ax_heat.fill_between([], [], color='b', alpha=0.2)

    return fig, (line_temp, line_peop, line_heat)


def main():
    try:
        kb = KnowledgeBase(DB_PARAMS)
        engine = InferenceEngine(kb)
        sim = OfficeSimulator()

        fig, lines = init_plots()
        line_temp, line_peop, line_heat = lines

        history_t, history_temp, history_peop, history_heat = [], [], [], []

        print("\n=== ЗАПУСК СИСТЕМЫ ОТОПЛЕНИЯ ОФИСА ===")

        # Сценарий дня: Ночь(0) -> Утро(2) -> Планерка(15) -> Обед(5) -> Работа(10) -> Вечер(0)
        people_scenario = [0, 2, 15, 5, 10, 0]

        step_count = 0
        for target_people in people_scenario:
            for _ in range(10):
                step_count += 1

                # Добавляем шум (кто-то вышел/зашел)
                current_people = target_people + np.random.randint(-1, 2)
                current_people = max(0, current_people)

                # 1. Датчик
                current_temp = sim.temperature

                # 2. Решение
                inputs = {
                    'RoomTemp': current_temp,
                    'PeopleCount': current_people
                }
                results = engine.compute(inputs)
                heater_action = results.get('HeaterPower', 0)

                # 3. Физика
                new_temp = sim.step(heater_action, current_people)

                # 4. Графики
                history_t.append(step_count)
                history_temp.append(current_temp)
                history_peop.append(current_people)
                history_heat.append(heater_action)

                line_temp.set_data(history_t, history_temp)
                line_peop.set_data(history_t, history_peop)
                line_heat.set_data(history_t, history_heat)

                for ax in fig.axes: ax.set_xlim(0, max(20, step_count + 5))
                plt.pause(0.05)

                print(f"Step {step_count:02d} | People: {current_people:2d} | "
                      f"Temp: {current_temp:5.2f}°C | Heater: {heater_action:5.1f}%")

        print("Симуляция рабочего дня завершена.")
        plt.ioff()
        plt.show(block=True)

    except Exception as e:
        print(f"Ошибка: {e}")


if __name__ == "__main__":
    main()

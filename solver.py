import heapq


def calculate_balances(members, expenses):
    balances = {person: 0.0 for person in members}

    for exp in expenses:
        payer = exp["payer"]
        amount = float(exp["amount"])
        shared_by = exp["participants"]

        if not shared_by or amount <= 0:
            continue

        share_per_person = amount / len(shared_by)
        balances[payer] += amount
        for person in shared_by:
            balances[person] -= share_per_person

    return {person: round(bal, 2) for person, bal in balances.items()}


def traditional_settle(expenses):
    transactions = []
    for exp in expenses:
        payer = exp["payer"]
        amount = float(exp["amount"])
        shared_by = exp["participants"]

        if not shared_by:
            continue

        share = round(amount / len(shared_by), 2)
        for person in shared_by:
            if person != payer and share > 0:
                transactions.append((person, payer, share))
    return transactions


def heuristic(state):
    non_zero_people = sum(1 for bal in state if abs(bal) > 0.05)
    return (non_zero_people + 1) // 2


def a_star_settle(balances):
    active = [(person, bal) for person, bal in balances.items() if abs(bal) > 0.05]
    if not active:
        return [], 0

    names = [item[0] for item in active]
    start_state = tuple(item[1] for item in active)

    pq = [(heuristic(start_state), 0, start_state, [])]
    visited = set()
    explored_nodes = 0

    while pq:
        f_cost, g_cost, state, path = heapq.heappop(pq)
        explored_nodes += 1

        rounded = tuple(round(x, 1) for x in state)
        if rounded in visited:
            continue
        visited.add(rounded)

        if all(abs(x) <= 0.05 for x in state):
            return path, explored_nodes

        debtor_idx = next(i for i, x in enumerate(state) if x < -0.05)
        debt_amount = -state[debtor_idx]

        for creditor_idx, credit_amount in enumerate(state):
            if credit_amount > 0.05:
                transfer = round(min(debt_amount, credit_amount), 2)

                new_state = list(state)
                new_state[debtor_idx] = round(new_state[debtor_idx] + transfer, 2)
                new_state[creditor_idx] = round(new_state[creditor_idx] - transfer, 2)
                new_state = tuple(new_state)

                new_g = g_cost + 1
                new_f = new_g + heuristic(new_state)
                new_path = path + [(names[debtor_idx], names[creditor_idx], transfer)]

                heapq.heappush(pq, (new_f, new_g, new_state, new_path))

    return [], explored_nodes
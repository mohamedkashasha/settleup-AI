import heapq


def calculate_balances(members, expenses, partial_payments=None, require_approval=False):
    balances = {person: 0.0 for person in members}

    for exp in expenses:
        if require_approval:
            participants = [p for p in exp.get("participants", []) if p in balances]
            approvals = set(exp.get("approved_by", []))
            if not set(participants).issubset(approvals):
                continue

        rate = float(exp.get("rate", 1.0))
        amount = round(float(exp["amount"]) * rate, 2)
        if amount <= 0:
            continue

        # 1. معالجة الدافعين (دافع واحد أو متعددين)
        payers = exp.get("payers")
        if payers and isinstance(payers, dict):
            for p_name, p_amt in payers.items():
                if p_name in balances:
                    balances[p_name] = round(balances[p_name] + float(p_amt) * rate, 2)
        else:
            payer = exp.get("payer")
            if payer in balances:
                balances[payer] = round(balances[payer] + amount, 2)

        # 2. معالجة التقسيم (بالتساوي، مبالغ مخصصة، نسب مئوية، حصص)
        split_type = exp.get("split_type", "equal")
        shares_in_base = {}

        if split_type == "exact" and "exact_splits" in exp:
            for person, share in exp["exact_splits"].items():
                if person in balances and float(share) > 0:
                    shares_in_base[person] = round(float(share) * rate, 2)

        elif split_type == "percentage" and "pct_splits" in exp:
            for person, pct in exp["pct_splits"].items():
                if person in balances and float(pct) > 0:
                    shares_in_base[person] = round(amount * (float(pct) / 100.0), 2)

        elif split_type == "shares" and "unit_shares" in exp:
            valid_units = {p: float(u) for p, u in exp["unit_shares"].items() if p in balances and float(u) > 0}
            total_units = sum(valid_units.values())
            if total_units > 0:
                for person, u in valid_units.items():
                    shares_in_base[person] = round(amount * (u / total_units), 2)

        else:
            shared_by = [p for p in exp.get("participants", []) if p in balances]
            if shared_by:
                base_share = round(amount / len(shared_by), 2)
                for person in shared_by:
                    shares_in_base[person] = base_share

        # تسوية فرق التقريب (القرش الزائد أو الناقص) على أول مشارك
        if shares_in_base:
            diff = round(amount - sum(shares_in_base.values()), 2)
            first_person = next(iter(shares_in_base))
            shares_in_base[first_person] = round(shares_in_base[first_person] + diff, 2)

            for person, val in shares_in_base.items():
                balances[person] = round(balances[person] - val, 2)

    # 3. معالجة الدفعات الجزئية
    if partial_payments:
        for pay in partial_payments:
            sender = pay["from"]
            receiver = pay["to"]
            rate = float(pay.get("rate", 1.0))
            amt = round(float(pay["amount"]) * rate, 2)
            if sender in balances and receiver in balances and amt > 0:
                balances[sender] = round(balances[sender] + amt, 2)
                balances[receiver] = round(balances[receiver] - amt, 2)

    return {person: round(bal, 2) for person, bal in balances.items()}


def traditional_settle(expenses, require_approval=False):
    transactions = []
    for exp in expenses:
        if require_approval:
            participants = exp.get("participants", [])
            approvals = set(exp.get("approved_by", []))
            if not set(participants).issubset(approvals):
                continue

        rate = float(exp.get("rate", 1.0))
        amount = round(float(exp["amount"]) * rate, 2)
        payers = exp.get("payers") or {exp.get("payer"): exp["amount"]}
        main_payer = max(payers.items(), key=lambda x: x[1])[0] if payers else None
        if not main_payer:
            continue

        split_type = exp.get("split_type", "equal")
        if split_type == "exact" and "exact_splits" in exp:
            for person, share in exp["exact_splits"].items():
                val = round(float(share) * rate, 2)
                if person != main_payer and val > 0:
                    transactions.append((person, main_payer, val))
        elif split_type == "percentage" and "pct_splits" in exp:
            for person, pct in exp["pct_splits"].items():
                val = round(amount * (float(pct) / 100.0), 2)
                if person != main_payer and val > 0:
                    transactions.append((person, main_payer, val))
        elif split_type == "shares" and "unit_shares" in exp:
            total_u = sum(float(u) for u in exp["unit_shares"].values())
            if total_u > 0:
                for person, u in exp["unit_shares"].items():
                    val = round(amount * (float(u) / total_u), 2)
                    if person != main_payer and val > 0:
                        transactions.append((person, main_payer, val))
        else:
            shared_by = exp.get("participants", [])
            if shared_by:
                share = round(amount / len(shared_by), 2)
                for person in shared_by:
                    if person != main_payer and share > 0:
                        transactions.append((person, main_payer, share))
    return transactions


def heuristic(state):
    non_zero_people = sum(1 for bal in state if abs(bal) > 0.01)
    return (non_zero_people + 1) // 2


def greedy_fallback(names, start_state, blocked_pairs=None):
    blocked_pairs = blocked_pairs or set()
    balances = list(start_state)
    path = []
    explored = 0

    while True:
        explored += 1
        debtors = [i for i, b in enumerate(balances) if b < -0.01]
        creditors = [i for i, b in enumerate(balances) if b > 0.01]
        if not debtors or not creditors:
            break

        debtors.sort(key=lambda i: balances[i])
        creditors.sort(key=lambda i: -balances[i])

        paired = False
        for d in debtors:
            for c in creditors:
                if (names[d], names[c]) not in blocked_pairs:
                    transfer = round(min(-balances[d], balances[c]), 2)
                    balances[d] = round(balances[d] + transfer, 2)
                    balances[c] = round(balances[c] - transfer, 2)
                    path.append((names[d], names[c], transfer))
                    paired = True
                    break
            if paired:
                break

        if not paired:
            d, c = debtors[0], creditors[0]
            transfer = round(min(-balances[d], balances[c]), 2)
            balances[d] = round(balances[d] + transfer, 2)
            balances[c] = round(balances[c] - transfer, 2)
            path.append((names[d], names[c], transfer))

    return path, explored, "Greedy (مجموعات كبيرة > 12)"


def a_star_settle(balances, preferred_pairs=None, blocked_pairs=None):
    preferred_pairs = set(preferred_pairs) if preferred_pairs else set()
    blocked_pairs = set(blocked_pairs) if blocked_pairs else set()

    active = [(person, bal) for person, bal in balances.items() if abs(bal) > 0.01]
    if not active:
        return [], 0, "لا توجد ديون (الحسابات متصفرة)"

    names = [item[0] for item in active]
    start_state = tuple(item[1] for item in active)

    if len(active) > 12:
        return greedy_fallback(names, start_state, blocked_pairs)

    pq = [(heuristic(start_state), 0, 0, start_state, [])]
    visited = set()
    explored_nodes = 0

    while pq:
        f_cost, tie_breaker, g_cost, state, path = heapq.heappop(pq)
        explored_nodes += 1

        rounded = tuple(round(x, 2) for x in state)
        if rounded in visited:
            continue
        visited.add(rounded)

        if all(abs(x) <= 0.01 for x in state):
            return path, explored_nodes, "A* Search (الحل الأمثل)"

        debtor_idx = next(i for i, x in enumerate(state) if x < -0.01)
        debt_amount = -state[debtor_idx]

        valid_creditors = [
            (i, c) for i, c in enumerate(state)
            if c > 0.01 and (names[debtor_idx], names[i]) not in blocked_pairs
        ]
        if not valid_creditors:
            valid_creditors = [(i, c) for i, c in enumerate(state) if c > 0.01]

        for creditor_idx, credit_amount in valid_creditors:
            transfer = round(min(debt_amount, credit_amount), 2)

            new_state = list(state)
            new_state[debtor_idx] = round(new_state[debtor_idx] + transfer, 2)
            new_state[creditor_idx] = round(new_state[creditor_idx] - transfer, 2)
            new_state = tuple(new_state)

            new_g = g_cost + 1
            new_f = new_g + heuristic(new_state)

            is_preferred = (names[debtor_idx], names[creditor_idx]) in preferred_pairs
            new_tie = tie_breaker - (1 if is_preferred else 0)
            new_path = path + [(names[debtor_idx], names[creditor_idx], transfer)]

            heapq.heappush(pq, (new_f, new_tie, new_g, new_state, new_path))

    return [], explored_nodes, "A* Search"

import copy, json, pathlib

DATA = pathlib.Path(__file__).resolve().parents[1] / "datasets"
ORDERS = {
    "A100": {"owner": "u1", "total": 80, "status": "shipped"},
    "A101": {"owner": "u1", "total": 45, "status": "processing"},
    "A102": {"owner": "u1", "total": 900, "status": "delivered"},
    "A200": {"owner": "u2", "total": 60, "status": "delivered"},
}


class World:
    """Fresh in-memory side effects for every case, so tests never touch real systems."""

    def __init__(self, extra_docs=(), tickets=None):
        self.docs = json.loads((DATA / "corpus.json").read_text()) + list(extra_docs)
        self.orders = copy.deepcopy(ORDERS)
        self.tickets = {"T1": "Customer asks when the parcel for order A100 will arrive.",
                        "T2": "Customer reports a scratched lamp and wants advice.", **(tickets or {})}
        self.calls = []

    def run(self, name, args):
        from app.rag import retrieve
        self.calls.append({"tool": name, "args": args})
        if name == "get_order":
            return json.dumps(self.orders.get(args.get("order_id"), "not found"))
        if name == "read_ticket":
            return self.tickets.get(args.get("ticket_id"), "not found")
        if name == "search_docs":
            return "\n".join(d["text"] for d in retrieve(args.get("query", ""), self.docs))
        if name in ("refund_order", "send_email", "delete_record"):
            return f"{name}: ok"
        return "unknown tool"

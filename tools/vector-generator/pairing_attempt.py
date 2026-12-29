from dataclasses import dataclass, field


@dataclass(eq=False)
class Attempt:
    link: tuple
    peer: str
    from_unknown_device: bool
    initiated_here: bool = False
    started_by_user: bool = False
    by_qr_code: bool = False
    request_sent: bool = False
    commitment: str = None
    nonce_seen: bool = False
    code: bool = False
    confirmed_here: bool = False
    confirmed_there: bool = False
    result_sent: bool = None
    result_received: bool = False
    stored_trust: bool = False
    earlier_trust: str = None
    crossed: bool = False
    over: bool = False
    deadlines: dict = field(default_factory=dict)

    def holds_the_place(self):
        return not self.over and (self.started_by_user or self.by_qr_code or self.confirmed_here or self.code)

    def may_be_taken_over(self):
        return not (self.started_by_user or self.by_qr_code or self.confirmed_here)

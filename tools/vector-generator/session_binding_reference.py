UNEXPECTED_MESSAGE = "unexpectedMessage"
ACCEPTED = "accepted"


ALWAYS_ALLOWED_TYPES = ("error",)


def initiator_answer(initiator_has_sent_a_binding_message, received_type):
    if initiator_has_sent_a_binding_message or received_type in ALWAYS_ALLOWED_TYPES:
        return ACCEPTED
    return UNEXPECTED_MESSAGE

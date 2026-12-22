from reliability_documents import reliability_documents
from reliability_receiver_cases import receiver_builders
from reliability_receiver_edge_cases import receiver_edge_builders
from reliability_receiver_flow_cases import receiver_flow_builders
from reliability_receiver_lifecycle_cases import receiver_lifecycle_builders
from reliability_window_cases import window_builders
from reliability_sender_cases import sender_builders
from reliability_sender_edge_cases import sender_edge_builders
from reliability_sender_flow_cases import sender_flow_builders
from reliability_sender_restart_cases import sender_restart_builders


def all_builders():
    return [*sender_builders(), *sender_flow_builders(), *sender_restart_builders(), *sender_edge_builders(), *receiver_builders(), *receiver_flow_builders(), *receiver_lifecycle_builders(), *receiver_edge_builders(), *window_builders()]


def build_reliability(library, tables):
    return reliability_documents(library, tables, all_builders())

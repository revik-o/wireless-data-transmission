from reliability_documents import reliability_documents
from reliability_amended_cases import amended_builders
from reliability_growth_cases import growth_builders
from reliability_moved_cases import moved_builders
from reliability_rate_cases import rate_builders
from reliability_retention_cases import retention_builders
from reliability_receiver_cases import receiver_builders
from reliability_receiver_edge_cases import receiver_edge_builders
from reliability_receiver_flow_cases import receiver_flow_builders
from reliability_receiver_lifecycle_cases import receiver_lifecycle_builders
from reliability_receiver_own_close_cases import receiver_own_close_builders
from reliability_window_cases import window_builders
from reliability_write_cases import write_builders
from reliability_sender_cases import sender_builders
from reliability_sender_edge_cases import sender_edge_builders
from reliability_sender_flow_cases import sender_flow_builders
from reliability_sender_restart_cases import sender_restart_builders
from reliability_report_cases import report_builders
from reliability_report_receiver_cases import report_receiver_builders
from reliability_done_entry_cases import done_entry_builders
from reliability_late_answer_cases import late_answer_builders
from reliability_commit_order_cases import commit_order_builders
from reliability_wait_sender_cases import wait_sender_builders
from reliability_wait_receiver_cases import wait_receiver_builders
from reliability_entry_sender_cases import entry_sender_builders
from reliability_entry_receiver_cases import entry_receiver_builders
from reliability_entry_directory_cases import entry_directory_builders
from reliability_entry_chunk_cases import entry_chunk_builders
from reliability_retention_end_cases import retention_end_builders


def all_builders():
    return [*sender_builders(), *sender_flow_builders(), *sender_restart_builders(), *sender_edge_builders(), *receiver_builders(), *receiver_flow_builders(), *receiver_lifecycle_builders(), *receiver_edge_builders(), *window_builders(), *growth_builders(), *rate_builders(), *moved_builders(), *retention_builders(), *amended_builders(), *write_builders(), *receiver_own_close_builders(), *report_builders(), *report_receiver_builders(), *done_entry_builders(), *late_answer_builders(), *commit_order_builders(), *wait_sender_builders(), *wait_receiver_builders(), *retention_end_builders(), *entry_sender_builders(), *entry_receiver_builders(), *entry_directory_builders(), *entry_chunk_builders()]


def build_reliability(library, tables):
    return reliability_documents(library, tables, all_builders())

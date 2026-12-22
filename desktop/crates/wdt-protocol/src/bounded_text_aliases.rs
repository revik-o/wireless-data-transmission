use crate::{CodePointBoundedText, ProtocolLimits, Utf8BoundedText};

pub type PersonText = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_PERSON_TEXT_BYTES }>;
pub type LogDetail = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_DETAIL_BYTES }>;
pub type CallReplyText = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_CALL_REPLY_BYTES }>;
pub type TransferTitle = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_TRANSFER_TITLE_BYTES }>;
pub type SavedRelativePath = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_PATH_BYTES }>;
pub type OperatingSystemVersion = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_VERSION_TEXT_BYTES }>;
pub type PhoneMessageText = Utf8BoundedText<0, { ProtocolLimits::MAXIMUM_PHONE_MESSAGE_TEXT_BYTES }>;
pub type ClipboardText = Utf8BoundedText<1, { ProtocolLimits::MAXIMUM_CONTROL_JSON_BYTES }>;
pub type DeviceName = CodePointBoundedText<1, { ProtocolLimits::MAXIMUM_DEVICE_NAME_CODE_POINTS }>;

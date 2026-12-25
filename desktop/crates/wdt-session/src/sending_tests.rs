use wdt_protocol::{ControlMessage, ErrorCode, Record};

use crate::session_harness::*;
use crate::{ConnectionIntent, ConnectionPurpose, SessionError, SessionInbound};

const TRANSFER: &str = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b";

fn offer_that_breaks_a_cross_field_rule() -> ControlMessage {
    let text = format!(
        r#"{{"type":"transferOffer","transferIdentifier":"{TRANSFER}","title":"t","itemCount":1,"items":[{{"itemIndex":0,"displayName":"a","itemKind":"file","sizeBytes":1}}],"manifestStreaming":false,"clipboardContentKind":"none","sentAtEpochMilliseconds":1}}"#
    );
    let Ok(ControlMessage::TransferOffer(mut offer)) = ControlMessage::decode(text.as_bytes()) else {
        panic!("not an offer");
    };
    offer.item_count = serde_json::from_str("2").unwrap();
    ControlMessage::TransferOffer(offer)
}

#[tokio::test(start_paused = true)]
async fn a_record_that_cannot_be_encoded_is_refused_to_the_caller_and_the_session_goes_on() {
    let fixtures = trusting_fixtures();
    let mut session = open(&fixtures, &presence_intent()).await;

    for broken in [segment_of(0), control_record("")] {
        let refused = send_record(&session, broken).await;

        assert!(matches!(refused, Err(SessionError::EncodingFailed)), "{refused:?}");
    }
    send_record(&session, Record::Pong).await.unwrap();

    assert_eq!(next_sent_record(&mut session).await, Record::Pong);
    settle().await;
    assert!(is_registered(&fixtures));
}

#[tokio::test(start_paused = true)]
async fn a_refused_message_does_not_bind_the_session() {
    let fixtures = trusting_fixtures();
    fixtures.trust_view.set_standing(
        crate::test_support::fingerprint_of_key_seed(2),
        crate::PeerStanding::TrustedByPairing,
    );
    let intent = ConnectionIntent::builder()
        .connection_purpose(ConnectionPurpose::Control)
        .build();
    let mut session = open_initiator(&fixtures, intent).await;

    let refused = send_message(&session, &offer_that_breaks_a_cross_field_rule()).await;
    let decision = format!(r#"{{"type":"transferCancel","transferIdentifier":"{TRANSFER}","reason":"userRequested"}}"#);
    send(&mut session, &control_record(&decision)).await;

    assert!(matches!(refused, Err(SessionError::EncodingFailed)), "{refused:?}");
    assert_eq!(
        error_code_of(Some(&next_sent_record(&mut session).await)),
        Some(ErrorCode::UnexpectedMessage)
    );
    session.connection.close_gracefully();
    let (records, _reason) = drain_to_end(&mut session.inbound).await;
    assert_eq!(records, Vec::<SessionInbound>::new());
}

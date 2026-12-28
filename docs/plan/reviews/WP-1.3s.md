# WP-1.3s reviews

## Engineer report summary (wdt-rust-engineer, 2026-12-29): done on Linux, not run on Windows

- Neither explanation is proven. The probe favours (a), a true yes: the same receiver with a buffer of 4,096 bytes held 12,288 and 8,189 bytes there, so "takes at most 4124" is no limit and 6,186 bytes can fit. No silent peer's acknowledged bytes grew after a quiet second.
- The test now decides by itself: at the moment our direction ends, on Windows, the peer's `BytesIn` minus our repeats must reach every byte written. A normal end while the peer lacks bytes fails, with all counters in the message. The old test is renamed `a_stranger_that_reads_nothing_gets_the_end_over_tcp_only_if_its_system_holds_every_byte`; on Linux it still demands the reset.
- New: `a_stranger_whose_system_cannot_hold_what_we_wrote_gets_a_reset_over_tcp`, one record of 60,000 bytes (Linux 16,000), precondition checked again after the wait.
- The counters of `wdt-tcp-acknowledgement` are public now, `BytesIn` added at offset 56, no new `unsafe`.
- 173 changed lines; session tests 20 of 20 (297); planted 4 of 4; clippy Linux and msvc, fmt, style gate clean.

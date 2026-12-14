# WDT coding style

These rules come from the project owner. They apply to Kotlin, Rust, TypeScript, HTML, SCSS, Android XML, build scripts and tool scripts. The style gate (`tools/style-gate`) checks the mechanical parts on every edit and in CI. Reviewers check the rest.

## 1. Principles

| Principle | What it means here |
|---|---|
| DRY | One home for every piece of knowledge. Shared behavior lives below the UI layer and is reused by both Android flavors. Protocol knowledge lives in PROTOCOL.md and the vectors. Tokens live in `design/tokens.json`. |
| KISS | The simplest design that meets the acceptance criteria. No abstraction until there are two real uses. No frameworks for one call site. |
| Single Responsibility | Each class, file, crate and module has one reason to change. Names such as `Utils`, `Helper`, `Manager`, `Common` or `Misc` are not allowed. Name the responsibility instead (`PathSanitizer`, `ChunkScheduler`). |
| Observer | Data that changes over time is exposed as a stream. Consumers call `subscribe()` and chain operators. Nobody polls. |
| Builder | Objects with three or more fields, or with optional fields, are created through a builder chain. |
| No comments | Code explains itself through names and structure. Documentation lives in `docs/`. |
| Full names | Names are complete words that say what something is or does. |

## 2. No comments, precisely

Not allowed anywhere in source files: line comments, block comments, KDoc, rustdoc (`///`, `//!`), JSDoc, HTML and XML comments, SCSS comments, TODO or FIXME markers, commented-out code, license headers, and region markers.

Instead:
- Rename, or extract a well-named function or type.
- Encode rules in types (sealed hierarchies, enums, value classes) and in tests whose names state the rule.
- Put rationale in `docs/architecture/DECISIONS.md` or the feature specs.
- Configure generators to emit no comments. If one cannot, exclude its output folder in `tools/style-gate/configuration.json` and say why in VERSION_BASELINE.md.
- Cargo's lock file is the one generated file with a fixed comment: `desktop/Cargo.lock` begins with Cargo's two-line `#` header, which Cargo writes on every run and cannot turn off. The style gate does not scan it, and VERSION_BASELINE.md records the exception.
- Lint suppressions use annotations or attributes (`@Suppress("...")`, `#[allow(...)]`), never comment directives. Prefer fixing the cause.

## 3. Names

We read "fully qualified names" as complete, unabbreviated, intention-revealing names.

- Variables, properties, parameters, functions, types, constants, modules, files and JSON fields.
- `transferIdentifier`, `deviceFingerprint`, `maximumParallelStreams`, `receivedByteCount`, `connectionTimeoutMilliseconds`.
- Not: `id`, `ctx`, `cfg`, `msg`, `btn`, `idx`, `tmp`, `err`, `req`, `res`, `conn`, `dev`, `info`, `util`, `mgr`, `max`, `min`, single letters, or Hungarian prefixes.
- Allowed acronyms are listed in `tools/style-gate/configuration.json` (`tcp`, `udp`, `url`, `uuid`, `json`, `qr`, `sas`, `ui`, `os`, `api`...). Write them as words in camelCase: `qrCodeScanner`, `tcpPort`, `uuidGenerator`.
- Units go into the name: `timeoutMilliseconds`, `sizeBytes`, `speedBytesPerSecond`.
- Constants: Kotlin `const val` and Rust `const` and `static` use SCREAMING_SNAKE_CASE, as ktlint and rustc require, with full words: `MAXIMUM_PARALLEL_STREAMS`, not `MAX_STREAMS`. TypeScript constants use camelCase: `maximumParallelStreams`. Prefer a named constant to an unexplained literal (D-54).
- Booleans read as statements: `isTrusted`, `hasPendingChunks`, `shouldAutoAccept`.
- Kotlin lambdas always name their parameter. Never use the implicit `it`.
- Test names state behavior: Kotlin `` fun `rejects relative path with parent directory component`() ``, Rust `fn rejects_relative_path_with_parent_directory_component()`, TypeScript `test('shows the transfer as paused when the peer pauses', ...)`. Android instrumented tests (`src/androidTest*`) use camelCase sentence names without backticks, because DEX files below API 30 forbid spaces in method names: `fun rejectsRelativePathWithParentDirectoryComponent()` (D-54).

## 4. Builder style

### Kotlin

```kotlin
class TransferOffer private constructor(
    val transferIdentifier: String,
    val title: String,
    val items: List<TransferItem>,
    val manifestStreaming: Boolean,
) {
    class Builder {
        private var transferIdentifier: String? = null
        private var title: String? = null
        private val items = mutableListOf<TransferItem>()
        private var manifestStreaming = false

        fun transferIdentifier(transferIdentifier: String) = apply { this.transferIdentifier = transferIdentifier }
        fun title(title: String) = apply { this.title = title }
        fun item(item: TransferItem) = apply { items.add(item) }
        fun manifestStreaming(manifestStreaming: Boolean) = apply { this.manifestStreaming = manifestStreaming }

        fun build() = TransferOffer(
            transferIdentifier = requireNotNull(transferIdentifier) { "transferIdentifier is required" },
            title = requireNotNull(title) { "title is required" },
            items = items.toList(),
            manifestStreaming = manifestStreaming,
        )
    }

    companion object {
        fun builder() = Builder()
    }
}

val transferOffer = TransferOffer.builder()
    .transferIdentifier(transferIdentifierGenerator.next())
    .title(selection.title)
    .item(selectedFolder)
    .manifestStreaming(true)
    .build()
```

Simple value types with one or two fields use a plain constructor or a `@JvmInline value class`.

### Rust

Derive builders with `bon`. Do not hand-write them.

```rust
#[derive(bon::Builder)]
pub struct TransferOffer {
    transfer_identifier: TransferIdentifier,
    title: String,
    items: Vec<TransferItem>,
    #[builder(default)]
    manifest_streaming: bool,
}

let transfer_offer = TransferOffer::builder()
    .transfer_identifier(TransferIdentifier::generate())
    .title(selection.title())
    .items(selection.items())
    .manifest_streaming(true)
    .build();
```

### TypeScript

Data shapes are `readonly` interfaces built with object literals. Use a builder class only for objects with five or more optional fields. Angular's own builders (`FormBuilder`) keep their chained style.

## 5. Observer style

The pattern is `subscribe()` followed by a chain of operators.

### Kotlin

`EventStream` (D-50) keeps one bounded buffer per event type, `publish` never suspends, and `subscribe<E>()` returns `Flow<EventStreamOutcome<E>>`: either `ReceivedEvent` or `EventStreamLagged(skippedEventCount)`. A consumer that must not miss events resynchronizes from state on a lag notice; a consumer of progress may skip it.

```kotlin
transferEventStream
    .subscribe<TransferProgressChanged>()
    .transform { eventStreamOutcome ->
        when (eventStreamOutcome) {
            is ReceivedEvent -> emit(eventStreamOutcome.event)
            is EventStreamLagged -> Unit
        }
    }
    .filter { transferProgressChanged -> transferProgressChanged.transferIdentifier == transferIdentifier }
    .map { transferProgressChanged -> transferProgressChanged.toSendingViewState() }
    .onEach { sendingViewState -> mutableViewState.value = sendingViewState }
    .launchIn(presentationScope)
```

State is a `StateFlow` and is never mutated from outside its owner.

### Rust

```rust
let mut progress_views = event_stream
    .subscribe::<TransferProgressChanged>()
    .filter_map(|event_outcome| ready(event_outcome.ok()))
    .filter(move |transfer_progress_changed| ready(transfer_progress_changed.transfer_identifier == transfer_identifier))
    .map(TransferProgressView::from);

while let Some(progress_view) = progress_views.next().await {
    progress_channel.send(progress_view)?;
}
```

### TypeScript (Angular)

RxJS uses `pipe` for operators. That is the closest equivalent of the chain style.

```typescript
export class SendingPanelComponent {
  private readonly desktopEventStream = inject(DesktopEventStream);
  readonly transferIdentifier = input.required<string>();

  readonly progressView = toSignal(
    this.desktopEventStream
      .subscribe(DesktopEventKind.TransferProgressChanged)
      .pipe(
        filter((transferProgressChanged) => transferProgressChanged.transferIdentifier === this.transferIdentifier()),
        map((transferProgressChanged) => toProgressView(transferProgressChanged)),
      ),
  );
}
```

Observables do not use the `$` suffix. Name them for what they carry: `transferProgressChanges`, `peerListUpdates`.

## 6. Structure

- One public top-level type per file, and the file is named after it.
- Package or module by feature first, then by layer.
- Functions longer than about 30 lines, or classes longer than about 200 lines, are suspects. Split them when they do more than one thing.
- Kotlin: prefer `val`. No `!!`. `lateinit` only for Android member injection. Sealed interfaces for states and events. Exhaustive `when`.
- Rust: `module_name.rs` files, not `mod.rs`. `pub(crate)` by default. `?` for errors. No `unwrap()`, `expect()` or `panic!` outside tests.
- TypeScript: `readonly` everywhere possible. No `any`. Strict mode. `inject()` instead of constructor parameters.

## 7. Errors and logging

- Errors are typed: sealed classes in Kotlin, `thiserror` enums in Rust, discriminated unions in TypeScript.
- Never swallow an error. Handle it, convert it, or return it.
- Logs carry no secrets, no clipboard contents and no full received paths at info level.

## 8. Tests

- Every behavior in a brief's acceptance criteria has a test whose name states it.
- Arrange, act and assert are separated by blank lines, not by comments.
- No sleeps for synchronization. Wait on events or state with timeouts.
- Shared protocol vectors are used by both implementations.

## 9. Tools

| Area | Formatting | Static checks |
|---|---|---|
| Kotlin | ktlint | detekt, Android lint (`NewApi` as error for the legacy flavor) |
| Rust | rustfmt | clippy with `-D warnings` |
| TypeScript, HTML, SCSS | Prettier | angular-eslint, TypeScript strict |
| All | | `tools/style-gate` (comments, implicit `it`, abbreviations) |

Configuration files for these tools contain no comments either.

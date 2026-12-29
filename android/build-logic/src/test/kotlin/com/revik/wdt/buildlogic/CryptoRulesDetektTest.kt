package com.revik.wdt.buildlogic

import org.gradle.testkit.runner.TaskOutcome
import org.junit.Rule
import org.junit.rules.TemporaryFolder
import kotlin.test.Test
import kotlin.test.assertEquals

class CryptoRulesDetektTest {
    @get:Rule
    val temporaryFolder = TemporaryFolder()

    @Test
    fun `the present callers pass and test sources may use every hook`() {
        val testSource = STYLE_SUPPRESSION + sourceOf(HOOK_CALLS + SEEDED_GENERATOR)
        val packageDirectory = PACKAGE_NAME.replace('.', '/')
        val build =
            fixture()
                .source(CRYPTO, "$packageDirectory/AllowedCalls.kt", ALLOWED_CALLS)
                .testSource(CRYPTO, "$packageDirectory/$PLANTED_FILE", testSource)

        val result = build.run(":core:crypto:detektMain", ":core:crypto:detektTest")

        assertEquals(TaskOutcome.SUCCESS, result.task(":core:crypto:detektMain")?.outcome)
        assertEquals(TaskOutcome.SUCCESS, result.task(":core:crypto:detektTest")?.outcome)
    }

    @Test
    fun `every forbidden call, subclass and suppression in main sources fails detektMain`() {
        val protocolPlants = RANDOMNESS_CALLS + OTHER_GENERATOR_CALLS + SUBCLASSES
        val cryptoPlants = protocolPlants + HOOK_CALLS + SUPPRESSIONS
        val build =
            fixture()
                .source(CRYPTO, PLANTED_FILE, sourceOf(cryptoPlants))
                .source(PROTOCOL, PLANTED_FILE, sourceOf(protocolPlants, imports = JAVA_IMPORTS))

        val result = build.runExpectingFailure(":core:protocol:detektMain", ":core:crypto:detektMain", "--continue")

        val unreported =
            unreported(result.output, CRYPTO, cryptoPlants, IMPORTS) +
                unreported(result.output, PROTOCOL, protocolPlants, JAVA_IMPORTS)
        assertEquals(emptyList(), unreported, result.output)
    }

    private fun unreported(
        output: String,
        moduleIdentifier: String,
        plants: List<Plant>,
        imports: List<String>,
    ): List<String> {
        val findings =
            output.lines().filter { line -> line.contains("${moduleIdentifier.replace(':', '/')}/src/main/") }
        return plants
            .withIndex()
            .filterNot { indexedPlant ->
                val position = "/$PLANTED_FILE:${firstPlantLine(imports) + indexedPlant.index}:"
                findings.any { line -> line.contains(position) && line.contains("[${indexedPlant.value.rule}") }
            }.map { indexedPlant -> "$moduleIdentifier ${indexedPlant.value}" }
    }

    private fun firstPlantLine(imports: List<String>): Int = imports.size + 4

    private fun sourceOf(
        plants: List<Plant>,
        imports: List<String> = IMPORTS,
    ): String {
        val header = listOf("package $PACKAGE_NAME", "") + imports.map { name -> "import $name" } + ""
        return (header + plants.map { plant -> plant.declaration }).joinToString("\n", postfix = "\n")
    }

    private fun fixture(): ThrowawayBuild =
        ThrowawayBuild(temporaryFolder.newFolder())
            .module(PROTOCOL, moduleScript(""))
            .module(CRYPTO, moduleScript("    api(project(\":$PROTOCOL\"))\n"))
            .repositorySources(PROTOCOL)
            .repositorySources(CRYPTO)
            .repositoryDetektConfiguration()

    private fun moduleScript(projectDependencies: String): String =
        "plugins {\n    id(\"wdt.kotlin-jvm-module\")\n}\n\n" +
            "dependencies {\n    implementation(libs.bouncycastle)\n$projectDependencies}\n\n" +
            "kotlin {\n    compilerOptions {\n        allWarningsAsErrors.set(false)\n    }\n}\n"

    private data class Plant(
        val rule: String,
        val declaration: String,
    )

    private companion object {
        const val CRYPTO = "core:crypto"
        const val PROTOCOL = "core:protocol"
        const val PACKAGE_NAME = "com.revik.wdt.crypto"
        const val PLANTED_FILE = "PlantedCalls.kt"
        const val STYLE_SUPPRESSION =
            "@file:Suppress(\"LongParameterList\", \"UnusedParameter\", \"MaxLineLength\", \"UnusedImport\")\n\n"

        val JAVA_IMPORTS =
            listOf("java.security.Provider", "java.security.SecureRandom", "java.security.Security")
        val IMPORTS = JAVA_IMPORTS + "org.bouncycastle.crypto.modes.ChaCha20Poly1305"

        const val ALLOWED_CALLS =
            "package $PACKAGE_NAME\n\n" +
                "import java.security.SecureRandom\n" +
                "import kotlin.random.Random\n\n" +
                "internal fun jitter(bound: Int): Int = Random.nextInt(bound)\n\n" +
                "internal fun freshGenerator(): SecureRandom = SecureRandom()\n"

        fun plainCalls(vararg expressions: String): List<Plant> =
            expressions.map { expression ->
                val name = "planted" + expression.hashCode().toUInt()
                Plant("ForbiddenMethodCall", "internal fun $name(): Any? = $expression")
            }

        fun calls(
            rule: String,
            vararg expressions: String,
        ): List<Plant> =
            expressions.map { expression ->
                val name = "planted" + expression.hashCode().toUInt()
                Plant(rule, "internal fun $name($PARAMETERS): Any? = $expression")
            }

        const val PARAMETERS =
            "random: SecureRandom, provider: Provider, bytes: ByteArray, " +
                "handshake: NoiseXxHandshake, result: HandshakeResult, state: TransportCipherState, " +
                "secret: SecretBytes, builder: NoiseXxHandshake.Builder"

        val RANDOMNESS_CALLS =
            plainCalls(
                "SecureRandom.getInstance(\"SHA1PRNG\")",
                "SecureRandom.getInstanceStrong()",
                "SecureRandom().setSeed(1L)",
                "SecureRandom().setSeed(ByteArray(8))",
                "SecureRandom(ByteArray(8))",
                "Security.addProvider(Security.getProviders().first())",
                "Security.insertProviderAt(Security.getProviders().first(), 1)",
            )

        val OTHER_GENERATOR_CALLS =
            plainCalls(
                "java.util.Random()",
                "(SecureRandom() as java.util.Random).setSeed(1L)",
                "java.lang.Math.random()",
                "java.util.concurrent.ThreadLocalRandom.current()",
                "kotlin.random.Random(1)",
                "kotlin.random.Random.nextBytes(8)",
                "kotlin.random.Random.Default.nextBytes(ByteArray(8))",
            )

        val SEEDED_GENERATOR = plainCalls("java.util.Random(1L)")

        val HOOK_CALLS =
            calls(
                "ForbiddenMethodCall",
                "result.startSasExchangeWith { random }",
                "result::startSasExchangeWith",
                "HandshakeResult.builder()",
                "HandshakeResult.Builder()",
                "SasResponder(bytes, random)",
                "SasInitiator(bytes, random)",
                "SasCode.derive(bytes, bytes, bytes)",
                "SasCode.deriveBytes(bytes, bytes, bytes)",
                "SasCode.Companion::deriveBytes",
                "SasCommitmentDigest.of(bytes, bytes)",
                "SasAwaitingReveal.builder()",
                "SasAwaitingReveal.Builder()",
                "builder.ephemeralKeyPairSource { X25519KeyPair.generate() }",
                "builder.diffieHellman(CheckedX25519())",
                "builder.replacedLengths(0..1)",
                "builder::replacedLengths",
                "X25519KeyPair.generate({ random })",
                "X25519KeyPair.generate({ random }) { privateKey -> privateKey }",
                "SendingCipher(state) { ChaCha20Poly1305() }",
                "ReceivingCipher(state) { ChaCha20Poly1305() }",
                "NoiseSymmetricState(bytes, NoiseKeyDerivation::derive)",
                "TransportCipherState(secret, 1uL)",
            )

        val SUBCLASSES =
            listOf(
                Plant("ForbiddenSuperclass", "internal class PlantedRandom : java.security.SecureRandom()"),
                Plant(
                    "ForbiddenSuperclass",
                    "internal val plantedObject: Any = object : java.security.SecureRandom() {}",
                ),
            )

        val SUPPRESSIONS =
            listOf(
                "INVISIBLE_MEMBER",
                "INVISIBLE_REFERENCE",
                "ERROR_SUPPRESSION",
                "invisible_member",
                "invisible_reference",
                "error_suppression",
                "ForbiddenMethodCall/randomnessAndProviders",
                "ForbiddenMethodCall/otherGenerators",
                "ForbiddenMethodCall",
                "detekt:ForbiddenMethodCall",
                "style:ForbiddenSuperclass",
                "style",
                "all",
            ).mapIndexed { index, name ->
                Plant("ForbiddenSuppress", "@Suppress(\"$name\") internal fun suppressed$index() = Unit")
            }
    }
}

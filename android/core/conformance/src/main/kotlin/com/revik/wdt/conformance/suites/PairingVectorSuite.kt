package com.revik.wdt.conformance.suites

import com.revik.wdt.conformance.json.JsonObject
import com.revik.wdt.conformance.json.JsonString
import com.revik.wdt.conformance.vectors.QrVectorCase
import com.revik.wdt.protocol.network.DeviceVisibility
import com.revik.wdt.protocol.network.InterfaceAddress
import com.revik.wdt.protocol.network.Ipv4Address
import com.revik.wdt.protocol.network.ListenerAddressSelector
import com.revik.wdt.protocol.network.LocalAddressPolicy
import com.revik.wdt.protocol.network.LocalSubnet
import com.revik.wdt.protocol.qr.PairingCode
import com.revik.wdt.protocol.qr.PairingCodeParser
import com.revik.wdt.protocol.qr.PairingCodeScan

internal object PairingVectorSuite {
    private const val FINGERPRINT_LENGTH = 64
    private const val TOKEN_LENGTH = 26

    fun run(): List<VectorSuiteReport> =
        listOf(
            report("qr/codes.json", { case -> requireNotNull(case.expected) }, ::codeOutcome),
            report(
                "qr/addresses.json",
                { case -> addressOutcomeText(requireNotNull(case.expected), requireNotNull(case.expected)) },
                ::addressOutcome,
            ),
            report("qr/listener-addresses.json", ::listenerExpectation, ::listenerOutcome),
        )

    private fun report(
        relativePath: String,
        expectedOutcomeOf: (QrVectorCase) -> String,
        actualOutcomeOf: (QrVectorCase) -> String,
    ) = VectorSuiteReport.of(
        relativePath,
        QrVectorCase.load(relativePath).cases,
        { case -> CaseExpectation(case.name) { expectedOutcomeOf(case) } },
        actualOutcomeOf,
    )

    private fun codeOutcome(case: QrVectorCase): String {
        val scan = PairingCodeParser(policyOf(case)).parse(case.fields.requireString("uri"))
        val isDecodedAsExpected =
            scan !is PairingCodeScan.Valid || matches(scan.pairingCode, case.fields.requireObject("decoded"))
        return if (isDecodedAsExpected) nameOf(scan) else "valid with other decoded values"
    }

    private fun nameOf(scan: PairingCodeScan): String =
        when (scan) {
            is PairingCodeScan.Valid -> "valid"
            PairingCodeScan.InvalidCode -> "invalidCode"
            PairingCodeScan.NewerVersion -> "newerVersion"
            PairingCodeScan.AddressNotLocal -> "addressNotLocal"
        }

    private fun matches(
        pairingCode: PairingCode,
        decoded: JsonObject,
    ): Boolean =
        pairingCode.host.toString() == decoded.requireString("host") &&
            pairingCode.port.toLong() == decoded.requireInteger("port") &&
            pairingCode.fingerprint.text == decoded.requireString("fingerprint") &&
            pairingCode.token.text == decoded.requireString("token") &&
            pairingCode.name == decoded.requireString("name")

    private fun addressOutcome(case: QrVectorCase): String {
        val address = case.fields.requireString("address")
        val policy = policyOf(case)
        val uri =
            listOf(
                "wdt://pair?version=1&host=$address&port=1&name=a",
                "fingerprint=${"0".repeat(FINGERPRINT_LENGTH)}",
                "token=${"A".repeat(TOKEN_LENGTH)}",
            ).joinToString("&")
        val typedAddress = requireNotNull(Ipv4Address.parse(address))
        val typed = if (policy.allows(typedAddress)) "valid" else "addressNotLocal"
        return addressOutcomeText(nameOf(PairingCodeParser(policy).parse(uri)), typed)
    }

    private fun addressOutcomeText(
        inCode: String,
        typed: String,
    ): String = "in a code $inCode, typed $typed"

    private fun policyOf(case: QrVectorCase): LocalAddressPolicy {
        val context = case.fields.optionalObject("context") ?: return LocalAddressPolicy(emptyList())
        val additionalSubnets =
            if ("additionalLocalSubnets" in context.memberNames) {
                context.requireArray("additionalLocalSubnets").map { element -> (element as JsonString).text }
            } else {
                emptyList()
            }
        val subnets = listOfNotNull(context.optionalString("localSubnet")) + additionalSubnets
        return LocalAddressPolicy(
            subnets.map { text ->
                InterfaceAddress(subnetOf(text.substringBefore('/'), text.substringAfter('/').toInt()), isUp = true)
            },
        )
    }

    private fun subnetOf(
        address: String,
        prefixLength: Int,
    ) = LocalSubnet(requireNotNull(Ipv4Address.parse(address)), prefixLength)

    private fun listenerExpectation(case: QrVectorCase): String =
        case.fields
            .requireArray("expectedBoundAddresses")
            .map { element -> (element as JsonString).text }
            .toString()

    private fun listenerOutcome(case: QrVectorCase): String {
        val visibility = case.fields.requireString("visibility")
        val interfaceAddresses =
            case.fields.requireObjects("interfaces").map { entry ->
                InterfaceAddress(
                    subnetOf(entry.requireString("address"), entry.requireInteger("prefixLength").toInt()),
                    entry.requireBoolean("up"),
                )
            }
        return ListenerAddressSelector
            .select(
                DeviceVisibility.entries.single { candidate -> candidate.wireName == visibility },
                case.fields.requireBoolean("pairingScreenOpen"),
                interfaceAddresses,
            ).map { address -> address.toString() }
            .toString()
    }
}

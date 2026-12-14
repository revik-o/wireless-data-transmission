package com.revik.wdt.spike.s1.verification

import org.bouncycastle.crypto.agreement.X25519Agreement
import org.bouncycastle.crypto.digests.Blake3Digest
import org.bouncycastle.crypto.digests.SHA256Digest
import org.bouncycastle.crypto.engines.ChaCha7539Engine
import org.bouncycastle.crypto.generators.Poly1305KeyGenerator
import org.bouncycastle.crypto.macs.HMac
import org.bouncycastle.crypto.modes.ChaCha20Poly1305
import org.bouncycastle.crypto.params.X25519PrivateKeyParameters

class ClassLoaderReport(val lines: List<String>, val allFromApplication: Boolean) {
    companion object {
        private const val PLATFORM_COPY_PROBE = "org.bouncycastle.crypto.digests.SHA256Digest"

        fun generate(): ClassLoaderReport {
            val bootLoader = Any::class.java.classLoader
            val inspected =
                listOf(
                    X25519Agreement::class.java,
                    X25519PrivateKeyParameters::class.java,
                    ChaCha20Poly1305::class.java,
                    ChaCha7539Engine::class.java,
                    Poly1305KeyGenerator::class.java,
                    SHA256Digest::class.java,
                    HMac::class.java,
                    Blake3Digest::class.java,
                )
            val lines = mutableListOf<String>()
            var allFromApplication = true
            inspected.forEach { inspectedClass ->
                val loader = inspectedClass.classLoader
                val fromApplication = loader != null && loader !== bootLoader
                allFromApplication = allFromApplication && fromApplication
                val codeSource = inspectedClass.protectionDomain?.codeSource?.location
                lines.add("${inspectedClass.name} loader=$loader fromApplication=$fromApplication codeSource=$codeSource")
            }
            lines.add("platform copy of $PLATFORM_COPY_PROBE visible to the boot loader: ${platformCopyExists(bootLoader)}")
            return ClassLoaderReport(lines, allFromApplication)
        }

        private fun platformCopyExists(bootLoader: ClassLoader?): Boolean =
            try {
                Class.forName(PLATFORM_COPY_PROBE, false, bootLoader)
                true
            } catch (missing: ClassNotFoundException) {
                false
            }
    }
}

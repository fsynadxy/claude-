package com.orangeflower.pet

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.nio.file.Files

class PairingTest {
    private val files = Files.createTempDirectory("pair").toFile()
    private val c = FakeContext(files)
    private fun skin(id: String) = Skins.find(c, id)!!
    private fun installMelo() {
        File(VoicePacks.dir(c, "melo"), ".installed").apply { parentFile!!.mkdirs(); writeText("x") }
    }

    @Test fun claudetteBringsHerCardAndVoiceAndClauGetsHersBack() {
        installMelo()
        assertEquals(CardStore.BUILTIN_ID, CardStore.active(c).id)
        val out = Pairing.switchLook(c, skin(Skins.CLAUDETTE))
        assertEquals(CardStore.CLAUDETTE_ID, out.card?.id)
        assertEquals("melo", out.voice?.id)
        assertEquals(CardStore.CLAUDETTE_ID, CardStore.active(c).id)
        assertEquals("melo", VoiceSettings.packId(c))

        Pairing.switchLook(c, skin(Skins.DEFAULT))
        assertEquals(CardStore.BUILTIN_ID, CardStore.active(c).id)
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
    }

    @Test fun changesMadeWhileWearingALookAreRemembered() {
        installMelo()
        val mine = CardStore.save(c, Card("", "我的角色", "人设", ""))
        CardStore.setActive(c, mine.id)            // in use with Claude before switching
        Pairing.switchLook(c, skin(Skins.CLAUDETTE))
        VoiceSettings.setPack(c, VoicePacks.BUILTIN)   // picked 华燕 for Claudette by hand
        Pairing.switchLook(c, skin(Skins.DEFAULT))
        assertEquals(mine.id, CardStore.active(c).id)
        Pairing.switchLook(c, skin(Skins.CLAUDETTE))
        assertEquals(CardStore.CLAUDETTE_ID, CardStore.active(c).id)
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
    }

    @Test fun aVoiceStillDownloadingIsSwitchedToOnceInstalled() {
        val out = Pairing.switchLook(c, skin(Skins.CLAUDETTE))
        assertEquals("melo", out.waitingFor?.id)
        assertNull(out.voice)
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
        installMelo()
        assertTrue(Pairing.onInstalled(c, "melo"))
        assertEquals("melo", VoiceSettings.packId(c))
        assertFalse(Pairing.onInstalled(c, "melo"))   // only once
    }

    @Test fun pickingAVoiceByHandCancelsTheWait() {
        Pairing.switchLook(c, skin(Skins.CLAUDETTE))
        Pairing.clearPending(c)
        installMelo()
        assertFalse(Pairing.onInstalled(c, "melo"))
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
    }

    @Test fun pairingOffOnlyChangesTheLook() {
        installMelo()
        Pairing.setEnabled(c, false)
        val out = Pairing.switchLook(c, skin(Skins.CLAUDETTE))
        assertFalse(out.changed)
        assertEquals(Skins.CLAUDETTE, Skins.active(c).id)
        assertEquals(CardStore.BUILTIN_ID, CardStore.active(c).id)
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
    }

    @Test fun claurieBringsHerOwnCardAndWaitsForHerVoice() {
        val out = Pairing.switchLook(c, skin(Skins.CLAURIE))
        assertEquals(CardStore.CLAURIE_ID, out.card?.id)
        assertEquals(VoicePacks.CLAURIE, out.waitingFor?.id)
        assertEquals(Lines.Who.CLAURIE, Lines.whoIs(CardStore.active(c).id))
        File(VoicePacks.dir(c, VoicePacks.CLAURIE), ".installed").apply { parentFile!!.mkdirs(); writeText("x") }
        assertTrue(Pairing.onInstalled(c, VoicePacks.CLAURIE))
        assertEquals(VoicePacks.CLAURIE, VoiceSettings.packId(c))
        Pairing.switchLook(c, skin(Skins.DEFAULT))
        assertEquals(CardStore.BUILTIN_ID, CardStore.active(c).id)
        assertEquals(VoicePacks.BUILTIN, VoiceSettings.packId(c))
    }

    @Test fun theThreeCardsGoByTheirOwnNames() {
        assertEquals(listOf("Claude", "Claudette", "Claurie"), CardStore.builtins.map { it.name })
        for (card in CardStore.builtins) assertFalse(card.name, (card.persona + card.greeting).contains("Clau娘"))
        val claurie = CardStore.claurie.persona
        assertTrue(claurie.contains("成年人"))
        // her examples keep to her own rule: nothing is ever written inside the brackets
        for (line in claurie.lines().filter { it.startsWith("{{char}}：") }) assertFalse(line, Regex("（[^（）]+）").containsMatchIn(line))
    }

    @Test fun claudetteIsABuiltInCard() {
        val card = CardStore.all(c).first { it.id == CardStore.CLAUDETTE_ID }
        assertTrue(card.builtin)
        assertTrue(card.persona.contains("成年人"))
        // a copy made from it is a normal custom card
        val copy = CardStore.save(c, card.copy(name = "Claudette（自定义）"))
        assertFalse(copy.builtin)
        assertTrue(copy.id != CardStore.CLAUDETTE_ID)
    }
}

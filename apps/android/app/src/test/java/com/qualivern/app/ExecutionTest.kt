package com.qualivern.app

import org.junit.Assert.*
import org.junit.Test

class ExecutionTest {
    @Test fun draftNeedsAnOfferedApiProfileButNeverACaseOrQueueAction() {
        val board = JobBoard("p", listOf(JobChoice("api","GET"), JobChoice("web","Web")), emptyList(), emptyList())
        assertEquals(JobInput("save_draft", "api"), board.draftInput("api"))
        assertNull(board.draftInput("web"))
        assertNull(board.draftInput("api-empty"))
        assertFalse(board.permits("api", ""))
        assertNull(board.copy(draft = RequestDraft("api", "t")).draftInput("api"))
    }

    @Test fun queueRequiresOfferedProfileAndVersion() {
        val board = JobBoard("p", listOf(JobChoice("web","Checkout")), listOf(JobChoice("v","TC-1")), emptyList())
        assertTrue(board.permits("web", "v"))
        assertFalse(board.permits("web", "old"))
        assertFalse(board.permits("other", "v"))
    }
}

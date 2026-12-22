package com.qualivern.app

import org.junit.Assert.*
import org.junit.Test

class ExecutionTest {
    @Test fun queueRequiresOfferedProfileAndVersion() {
        val board = JobBoard("p", listOf(JobChoice("web","Checkout")), listOf(JobChoice("v","TC-1")), emptyList())
        assertTrue(board.permits("web", "v"))
        assertFalse(board.permits("web", "old"))
        assertFalse(board.permits("other", "v"))
    }
}

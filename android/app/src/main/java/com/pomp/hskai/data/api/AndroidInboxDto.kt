package com.pomp.hskai.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class AndroidInboxResponse(
    val ok: Boolean,
    val notifications: List<InboxNoticeDto> = emptyList(),
    val notices: List<InboxNoticeDto> = emptyList(),
    @SerialName("payment_reviews") val paymentReviews: List<InboxPaymentDto> = emptyList(),
    @SerialName("payment_action") val paymentAction: InboxPaymentDto? = null,
)

@Serializable
data class InboxNoticeDto(
    val id: Int,
    val key: String = "",
    val title: String = "",
    val body: String = "",
    val action: String = "",
    @SerialName("created_at") val createdAt: String = "",
)

@Serializable
data class InboxPaymentDto(
    @SerialName("payment_id") val paymentId: Int,
    val status: String,
    @SerialName("plan_type") val planType: String = "",
    @SerialName("reviewed_at") val reviewedAt: String = "",
    val amount: String = "",
    val currency: String = "",
    val reason: String? = null,
)

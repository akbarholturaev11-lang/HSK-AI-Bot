"""v1 deterministic contract parity with Shop's canonical contract.ts.

This evaluator is a contract check, never a substitute for JWT verification,
PKCE, server sessions or database compare-and-swap in the runtime adapters.
"""
CONTRACT_VERSION = "hsk-ai-shop-auth-contract/v1"
FIXTURE_VERSION = "2026-12-18.v1"
FORBIDDEN_CLAIMS = {"global_user_id","learner_history","learner_grades","learner_pro",
    "payment_details","order_numbers","addresses","provider_access_token","provider_refresh_token","role","admin","owner"}


def result(outcome, error=None, customer=None, fresh=False):
    accepted = outcome in {"allow_reuse","allow_create_shop_membership"}
    return dict(accepted=accepted,outcome=outcome,errorCode=error,resolvedShopCustomerId=customer,
        createsLearnerEnrollment=False,exposesOtherOwnerData=False,rotatesShopSession=accepted,requiresFreshProof=fresh)


def evaluate_shared_auth(config, assertion, context):
    a,c = assertion,context
    def deny(error,fresh=False):
        return result("deny",error,fresh=fresh)
    checks = [
        (a["purpose"] == "shop_bot_updates_pairing","updates_channel_not_auth",True),
        (a["iss"] != config["issuer"],"unsupported_issuer",False),
        (a["aud"] != config["audience"] or a["azp"] != config["clientId"],"invalid_audience",False),
        (a["purpose"] != "shop_customer_signin","invalid_purpose",False),
        (a["scope"] != "openid","invalid_scope",False),
        (not a["sub"].strip(),"missing_subject",False),
        (bool(set(a["extraClaims"]) & FORBIDDEN_CLAIMS),"forbidden_claim_present",False),
        (a["alg"] not in config["allowedAlgorithms"],"unsupported_algorithm",False),
        (not any(k["kid"]==a["kid"] and k["alg"]==a["alg"] and k["status"]=="active" for k in config["activeKeys"]),"unknown_signing_key",False),
        (a["exp"] <= c["nowEpochSeconds"],"token_expired",True),
        (a["iat"] > c["nowEpochSeconds"]+config["maxClockSkewSeconds"],"clock_skew_exceeded",False),
        (not c["callbackUri"].startswith("https://") or c["callbackUri"] not in config["registeredCallbacks"],"invalid_callback",False),
        (c["stateReplayed"],"state_replayed",True), (c["stateExpired"],"state_expired",True),
        (c["initiatingBrowserId"] != c["callbackBrowserId"],"browser_binding_mismatch",True),
        (c["pkceCodeChallenge"] != c["pkceVerifierDigest"],"pkce_mismatch",False),
        (a["nonce"] != c["expectedNonce"],"nonce_mismatch",False),
        (a["accountStatus"] == "deleted","account_deleted",True),
        (a["accountStatus"] == "blocked","revoked_epoch",True)]
    for condition,error,fresh in checks:
        if condition:
            return deny(error,fresh)
    bindings = [b for b in c["shopLocalBindings"] if
        (b["issuerSub"] is not None and b["issuerSub"] == a["sub"]) or
        (a["verifiedTelegramSub"] is not None and b["verifiedTelegramSub"] == a["verifiedTelegramSub"])]
    if len({b["customerId"] for b in bindings})>1:
        return deny("owner_collision",True)
    matched = bindings[0] if bindings else None
    if matched:
        if matched["status"]=="deleted":
            return deny("account_deleted",True)
        if matched["status"]=="revoked" or a["revocationEpoch"]<matched["minRevocationEpoch"]:
            return deny("revoked_epoch",True)
    if c["activeShopCustomerId"] is not None and (not matched or c["activeShopCustomerId"]!=matched["customerId"]) and not c["explicitSwitchConfirmed"]:
        return result("require_switch_confirmation","owner_mismatch")
    if not c["acknowledgementsAccepted"]:
        return result("require_acknowledgements","acknowledgements_required",matched["customerId"] if matched else None)
    return result("allow_reuse" if matched else "allow_create_shop_membership",customer=matched["customerId"] if matched else None)

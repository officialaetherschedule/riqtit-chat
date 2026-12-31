# Riqtit Savings — Terms and Conditions

**Version 1.0 — 31 December 2026**

These Terms and Conditions (the "Terms") govern your access to and use of
**Riqtit Savings**, the savings module of the Riqtit chat platform, operated by
**[Platform Operator Legal Name]** (the "Operator", "we", "us" or "our"). Riqtit
Savings lets you participate in rotating savings groups (digital susu / ROSCA),
save towards personal goals, and redeem savings with approved partner
merchants, with all payments processed through our payment processor, Paystack.

These Terms are served in the app at `/legal/terms`. By creating a Riqtit
Savings profile, joining a group, or making any payment through the service,
you accept these Terms and the [Riqtit Savings Privacy Policy](PRIVACY_POLICY.md)
(served at `/legal/privacy`). If you do not accept them, do not use the
service.

---

## 1. Definitions

| Term | Meaning |
|---|---|
| **Riqtit Savings** | The savings module of the Riqtit chat platform operated by the Operator, comprising rotating savings groups, individual goal savings and partner-merchant redemptions. |
| **Riqtit chat platform** | The self-hosted team chat application through which you sign in to Riqtit Savings and receive notifications and receipt cards. |
| **Group** / **Rotating Savings Group** | A pool of members who each contribute a fixed amount on a fixed cadence, with one member receiving the pooled payout in each cycle (digital susu / ROSCA). |
| **Contribution** | The fixed amount you must pay into your group in each payout cycle. |
| **Security Deposit** | The collateral amount held from each member, scaled by their slot, that secures the member's continued participation. |
| **Slot** | A member's position in the group's payout order. Slot *S* is paid in cycle *S*. |
| **Payout** | The disbursement of a cycle's collected funds to the member whose slot is due. |
| **Group Reserve** | A per-cycle buffer withheld from contributions and held for the group, refunded equally when the group completes. |
| **Rule Lock** | The moment a group becomes ACTIVE, after which its rules can never be changed. |
| **rule_hash** | A SHA-256 fingerprint of the group's canonical rules, posted as an uneditable receipt in the group's chat room when the group activates. |
| **Trust Score** | A score from 0 to 100 (starting at 100) that reflects your payment reliability in groups. |
| **Paystack** | Our payment processor, which collects contributions and disburses payouts by Mobile Money and card in Ghana Cedis (GHS). |
| **Pesewas** | The minor unit of GHS: 1 GHS = 100 pesewas. All internal records are kept in pesewas. |

## 2. Eligibility — Strict 18+ Age Restriction

1. **You must be at least 18 years old to use Riqtit Savings.** This is a
   strict, non-waiverable condition. The service is not offered to minors, and
   no minor may be registered as a user or group member.
2. Your date of birth is validated at profile completion: any date of birth
   that shows you are under 18 is rejected at the point of signup with error
   `ERR_UNDERAGE_USER_FORBIDDEN`, and the database itself refuses to store an
   under-age birth date (the `users_adult_only` constraint). There is no way
   around this gate, including via Google sign-in.
3. You represent and warrant that all profile information you provide,
   including your full legal name, date of birth and mobile number, is
   accurate and belongs to you. Providing false identity information is
   grounds for immediate suspension under Section 15.

## 3. Account Creation and Sign-In

1. Access to Riqtit Savings is through **single sign-on with your Riqtit chat
   platform account**. There is no separate Riqtit Savings username or
   password. If you choose "Continue with Google" on the chat platform, the
   identity Google returns (name, email address, Google subject identifier and
   email-verification status) is used to create your chat-linked record.
2. Before you can use any savings feature, you must complete a **mandatory
   profile**: your **full legal name, date of birth, gender, country, and a
   verified mobile number** (in international format, e.g. `+233…`, required
   for Mobile Money). Your city/region is optional but recommended.
3. Until your profile is complete, all financial features are blocked: the
   service returns `ERR_PROFILE_INCOMPLETE` and tells you exactly which fields
   are missing. You will be prompted to complete your profile when you open
   Riqtit Savings in chat.
4. You must keep your chat platform credentials secure. Activity carried out
   through your signed-in session is presumed to be carried out by you. Notify
   us immediately if you believe your account has been compromised.

## 4. The Service — Overview

Riqtit Savings offers three features, each of which may be enabled or disabled
by the Operator:

1. **Rotating savings groups** (public or private) — Section 6.
2. **Individual goal savings** — Section 10.
3. **Partner merchant redemptions** — Section 11.

## 5. Fees, Charges and Their Configuration

The Operator maintains all fees and charges as live configuration, so the
figures below are the **current defaults** and may be adjusted by the Operator
at any time without a code release. Every change is recorded in the platform's
immutable audit log. We will publish notice of any material change to fees
through the service before it takes effect.

| Charge | Default | Where it applies |
|---|---|---|
| Platform payout fee | **2.00%** of the gross payout amount | Deducted from each group payout before disbursement; the net remainder is transferred to you. |
| Group reserve buffer | **1.00%** of each contribution | Withheld into the group's reserve every cycle; any unused reserve is refunded to members in equal shares when the group completes. |
| Late administration fee | **GHS 10.00** per missed payment | Debited from your security deposit when a missed payment is covered (Section 8). |
| Early-exit (pre-payout default) penalty | **10.00%** of (contributions paid + remaining deposit) | Deducted when you default before receiving your payout (Section 8.2). |
| Instant-payout express fee | **GHS 10.00** (optional) | Applied to instant disbursements when the instant payout mode is used (Section 9). |

You pay **no platform fee** when you redeem savings with a partner merchant
(Section 11) and **no fee** to create, join or hold a group. Paystack may apply
its own charges to the Operator; any user-facing charge is limited to the table
above.

## 6. Rotating Savings Groups

### 6.1 Creating and joining

1. Groups are created in chat (`/riqtit create`) or in the web app, and are
   either **PUBLIC** (discoverable and joinable by any eligible member) or
   **PRIVATE** (joinable only by invitation/link from the creator).
2. The creator sets the group's rules: contribution amount (in GHS), cadence
   (contribution period in days), target number of members (2–100), deposit
   policy and visibility. The payout schedule is **rotational**: exactly one
   member is paid per cycle, in slot order.
3. Joining a group assigns you the next available **slot** and shows you the
   exact **security deposit** required for that slot before you pay.

### 6.2 Slot-based security deposits

Your security deposit is a multiple of one contribution and depends on where
your slot falls in the payout order — members paid earlier pose more risk to
the pool, so they post more collateral:

| Slot band | Multiplier (of one contribution) |
|---|---|
| Early slots (first third) | **2.5×** |
| Middle slots (middle third) | **1.5×** |
| Late slots (final third) | **1.0×** |

**Private groups** may instead choose a **flat 1×** deposit for all members.
The multiplier set (`{"early": 2.5, "middle": 1.5, "late": 1.0}`) is platform
configuration and may be adjusted by the Operator, but the deposit shown to you
when you join is the deposit that applies to you for the life of the group.
Deposits are held by the platform while the group runs and are applied only as
described in Section 8 or refunded when the group completes.

### 6.3 The rule lock and the rule_hash receipt

1. When the group has filled and the creator activates it, the platform
   computes a **cryptographic fingerprint (`rule_hash`)** of the group's exact
   rules — contribution amount, cadence, deposit policy, target members, payout
   schedule and visibility — and posts it as an **uneditable system receipt
   card** in the group's chat room.
2. **From the moment a group is ACTIVE, its rules are permanently locked.**
   Neither the creator, the members, nor the Operator can change the
   contribution amount, cadence, deposit policy, target member count, payout
   schedule or visibility of an active group — the database rejects any such
   change (`ERR_ACTIVE_GROUP_RULES_LOCKED`).
3. You agree that the locked rules, as evidenced by the `rule_hash` receipt,
   are binding on all members, and that the receipt card is the authoritative
   record of those rules.

### 6.4 Group lifecycle

A group moves through exactly these states:

```
DRAFT  →  FUNDING_LOCK  →  ACTIVE  →  COMPLETED
                ↘ CANCELLED (only before ACTIVE)
```

1. **DRAFT / FUNDING_LOCK** — the group is filling. A group may be cancelled
   **only before it becomes ACTIVE**. Once the group is in FUNDING_LOCK,
   members' deposits are committed to the group.
2. **ACTIVE** — rules are locked (Section 6.3) and cycles run. **An active
   group cannot be deleted** — the database refuses deletion while the group is
   in FUNDING_LOCK or ACTIVE (`ERR_ACTIVE_GROUP_DELETE_FORBIDDEN`). The group
   only leaves ACTIVE when every payout cycle has been settled.
3. **COMPLETED** — all payout cycles have been paid out. Remaining security
   deposits are returned to members and any unused group reserve is refunded in
   equal shares (Section 5).

## 7. Contributions, Payouts and Payout Schedules

1. Each cycle, every active member must pay the contribution set in the locked
   group rules, by Mobile Money or card through Paystack, using the payment
   flow in chat (`/riqtit pay`) or the web app.
2. **Cycles settle daily at the configured cut-off time (default 23:59 UTC),
   after the grace period (default 24 hours) has elapsed since the cycle
   closed.** The exact cut-off and grace period are platform configuration and
   may be adjusted by the Operator.
3. Payouts are **rotational**: the member whose slot matches the cycle receives
   that cycle's collected funds, less the platform payout fee (Section 5). One
   member is paid per cycle; slot *S* is paid in cycle *S*.
4. You authorize the platform to hold all funds received through the service
   with its payment processor and to disburse payouts to your verified Mobile
   Money number or card via Paystack. Payouts are made only to payment
   instruments registered in your own name.

## 8. Missed Payments, Defaults and Automated Enforcement

You are responsible for paying every contribution on time. If you miss a
payment, the platform's settlement worker applies the following automated
consequences **without further notice**. "Post-payout" means you have already
received your own payout; "pre-payout" means you have not.

### 8.1 Post-payout misses (after you have been paid)

| Event | Automated consequence |
|---|---|
| **1st missed payment** | (a) The missed contribution is covered from your security deposit; (b) a **late administration fee of GHS 10.00** is debited from your deposit; (c) your **trust score is reduced by 15 points**; (d) an alert receipt is posted in the group's chat room; and (e) the platform **automatically charges your saved Paystack payment authorization** for the amount needed to replenish your security deposit to its required level (Section 12). |
| **2nd consecutive missed payment** | You are placed in **default (`OPTED_OUT_DEFAULT`)**: (a) your remaining security deposit is **swept into the group's reserve**; (b) your **trust score is set to zero**; (c) your **wallet is frozen** across Riqtit Savings; (d) the **hash of your Ghana Card is blacklisted from all public groups**; and (e) your **slot is offered to the takeover waitlist** for another member to fill. |

A missed payment is "consecutive" if you also missed the immediately preceding
one; paying on time resets the count.

### 8.2 Pre-payout misses (before you have been paid)

| Event | Automated consequence |
|---|---|
| **1st missed payment** | Covered from your security deposit; you are placed in a **warning (`WARNING_DELINQUENT`) state** and must bring your deposit back to its required level. |
| **2nd consecutive missed payment** | You are **removed from the group (`OPTED_OUT_PRE_PAYOUT`)**. When your slot is taken over by another member, or the group completes, you are refunded **(contributions you paid + your remaining security deposit), less the 10% early-exit penalty**, which is paid into the group's reserve for the remaining members. |

### 8.3 Trust score and the public-group blacklist

Your trust score starts at 100 and reflects your payment reliability in
groups. A default (Section 8.1) blacklists the salted hash
of your Ghana Card from joining **public** groups. Blacklisting is enforced
against the card, not just the account, to prevent re-registration. The
Operator may, on appeal (Section 15.3), restore eligibility where a default was
caused by demonstrable platform or bank error.

### 8.4 Slot takeover

When a defaulting member's slot is freed, it is offered to the next eligible
member on the group's **takeover waitlist**, in waitlist order. A takeover
member assumes the slot's payout position and its deposit obligations.

## 9. Auto-Payout Modes

The platform's payout release is governed by a live-configurable mode:

| Mode | Behaviour |
|---|---|
| **Instant on pot full** | The payout is initiated automatically as soon as the cycle's pot is complete. An optional **express fee of GHS 10.00** applies to instant disbursements. |
| **Scheduled time (GMT)** | Payouts are released automatically at the configured schedule time. |
| **Manual admin approval above threshold** | Payouts **above the configured threshold (default GHS 50,000.00)** are held for an administrator's approval before release; smaller payouts proceed automatically. |

The Operator may also pause all automatic payouts globally (for example during
an incident); held or paused payouts are released once automatic processing
resumes or an administrator approves them.

## 10. Individual Goal Savings

1. You may create personal savings goals, each with a name, a target amount and
   an optional target date, and make deposits by Mobile Money or card through
   Paystack.
2. When a goal reaches its target it is marked completed and you may withdraw
   the saved amount.
3. **Early withdrawal** — withdrawing before the goal's target is met — carries
   an **early-withdrawal penalty**, which is shown to you for confirmation
   before you submit the withdrawal. If you confirm, the net amount (less the
   penalty) is paid out to your registered payment instrument.

## 11. Partner Merchant Redemptions

1. The Operator maintains a directory of **approved partner merchants**. You
   may redeem eligible savings directly with a partner merchant.
2. **You pay zero platform fees on merchant redemptions.** The merchant pays
   the platform an affiliate commission of between **3% and 7%** of the
   redemption value, configured per merchant. This commission does not increase
   the price you pay.
3. Redemptions are settled through Paystack split payments to the merchant's
   registered subaccount. Goods and services are supplied by the merchant, and
   complaints about goods or services are the merchant's responsibility,
   although we will assist where we can.

## 12. Your Authorization for Recurring Charges

1. When you make your first group payment, Paystack may create a **payment
   authorization** (a recurring-debit mandate) linked to your Mobile Money
   number or card. You expressly authorize the platform to store this
   authorization and to **charge it automatically** to replenish your security
   deposit after a covered missed payment (Section 8.1) or to collect any
   amounts you owe under these Terms.
2. This authorization remains in force until you cancel it with Paystack or
   your bank/telecom provider, or your group completes. Cancelling the mandate
   does not cancel your obligation to pay contributions; it simply means any
   miss will be handled under Section 8.
3. You may dispute any charge through Paystack, your bank or your telecom
   provider, and nothing in these Terms limits your statutory rights.

## 13. Records, the Ledger and Statements

1. All money movements are recorded in a **double-entry, append-only ledger**
   denominated in pesewas: every transaction is recorded as balanced debits and
   credits, ledger rows can never be edited or deleted (not even by the
   Operator), and your balance is always derived from those records.
2. Receipt cards posted to your group's chat room (contributions paid, deposits
   deducted, opt-outs, payouts) are system records and cannot be edited by
   members.
3. Every user and administrator action on the platform is also recorded in an
   immutable audit log. If you believe a record is wrong, contact support
   (Section 17); a correcting entry may be appended, but no entry is ever
   overwritten.

## 14. Status of the Platform

Riqtit Savings is a savings-group management, goal-tracking and payments
service. Unless separately disclosed to you in writing, the Operator is **not a
bank or licensed deposit-taking financial institution**, and balances in Riqtit
Savings are **not bank deposits** and are not insured by any deposit-protection
scheme. Funds are held with our payment processor (Paystack) and recorded in
our ledger. Participation in a group is an arrangement between members
facilitated by the platform; returns come solely from the pooled
contributions of members — the platform does not promise any interest,
investment return or profit.

## 15. Suspension, Wallet Freezing and Appeals

### 15.1 Freezing

We may freeze your wallet and suspend your access to some or all of the service
where we reasonably suspect fraud, payment abuse, use of false identity
information, a material breach of these Terms, or where required by law. A
frozen wallet cannot transact until unfrozen; funds in a frozen wallet remain
recorded in the ledger to your credit.

### 15.2 What a freeze means

While your wallet is frozen you will receive `ERR_WALLET_FROZEN` on financial
actions. A freeze is not a default and does not by itself trigger the
consequences in Section 8.

### 15.3 Right of appeal

You may appeal any freeze, blacklist or default determination by contacting
support (Section 17) with the transaction references concerned. We will
respond, investigate in the ledger and audit records, and lift the measure
where it was applied in error. Where a freeze or blacklist was applied
wrongly, we will restore your access, correct your trust score, and take
reasonable steps to cure any resulting loss of group participation.

## 16. Your Responsibilities

You agree that you will not, among other things:

1. use Riqtit Savings if you are under 18, or on behalf of anyone under 18;
2. register with a name, date of birth, phone number or Ghana Card that is not
   yours, or operate multiple identities;
3. join a group you do not intend to pay, or use the group structure for any
   unlawful purpose, including money laundering or the financing of terrorism;
4. attempt to reverse, chargeback or otherwise frustrate a contribution after
   receiving a payout;
5. interfere with the platform, its records, or its integration with the chat
   platform or Paystack;
6. scrape, resell or commercially exploit the service.

## 17. Notices and Contact

Any notice to the Operator must be sent to **[Platform Operator Legal Name]**,
**[Registered Address]**, marked for the attention of Support, or by email to
**[Support Email Address]**. Day-to-day support is also available in chat
through the Riqtit chat platform.

## 18. Disclaimers and Limitation of Liability

1. The service is provided on an "as is" and "as available" basis. To the
   fullest extent permitted by law, we disclaim all implied warranties,
   including merchantability, fitness for a particular purpose and
   non-infringement.
2. We do not warrant that payouts will be instant, that Mobile Money or card
   rails will be available at all times, or that the service will be
   uninterrupted or error-free. Payout timing depends on Paystack, your telecom
   provider and your bank.
3. To the extent permitted by law, the Operator's aggregate liability to you
   arising out of or in connection with the service is limited to the total
   amount of fees you paid to the Operator in the twelve (12) months preceding
   the claim, or GHS 500.00, whichever is greater. We are not liable for
   indirect, incidental, special, consequential or punitive damages, or for
   losses arising from the conduct of other group members (including their
   defaults) other than through the application of the deposit and reserve
   mechanics in Sections 6 and 8.
4. Nothing in these Terms excludes or limits liability that cannot lawfully be
   excluded, including liability for death or personal injury caused by
   negligence, or for fraud.

## 19. Indemnity

You agree to indemnify and hold harmless the Operator and its officers,
employees and agents against any claim, loss or expense arising from your
breach of these Terms, your fraud or misrepresentation, or any amount we are
required to pay (including fines) because of information you provided being
false.

## 20. Termination

1. You may stop using the service at any time, but you cannot leave an ACTIVE
   group except through the opt-out mechanics in Section 8, and amounts you
   have committed to a running group remain governed by the group's locked
   rules.
2. We may terminate or suspend your access for material breach, suspected
   fraud, or where required by law, without prejudice to the automated
   enforcement in Section 8 and the audit and ledger immutability in Section 13.
3. On termination, amounts standing to your credit outside a running group will
   be returned to your registered payment instrument after deduction of any
   amounts you owe.

## 21. Dispute Resolution and Governing Law

1. These Terms and any dispute arising out of or in connection with them or the
   service are governed by the **laws of the Republic of Ghana**.
2. If you have a complaint, contact support first (Section 17); we will attempt
   to resolve it in good faith within a reasonable period.
3. If a dispute is not resolved amicably, you and the Operator agree to attempt
   to settle it by mediation before a single mediator agreed by both parties,
   and if mediation fails within thirty (30) days, the dispute shall be
   referred to the **courts of Ghana**. Nothing in this Section prevents either
   party from seeking urgent interim relief.

## 22. Amendments

We may amend these Terms from time to time. The current version is always
available at `/legal/terms`. Material amendments will be announced through the
service before they take effect; continued use after the effective date
constitutes acceptance. If you do not accept an amendment, you must stop using
the service (subject to Section 20 for groups in progress).

## 23. Severability

If any provision of these Terms is held invalid, illegal or unenforceable, that
provision will be modified to the minimum extent necessary to make it
enforceable, or struck, and the remaining provisions will continue in full
force and effect.

## 24. Entire Agreement

These Terms, together with the [Riqtit Savings Privacy Policy](PRIVACY_POLICY.md),
the locked rules of any group you join (as evidenced by its `rule_hash`
receipt), and any express terms disclosed in the payment flow, constitute the
entire agreement between you and the Operator regarding the service.

---

*© 2026 [Platform Operator Legal Name]. Riqtit Savings is a module of the
Riqtit chat platform. All rights reserved.*

# Riqtit Savings — Privacy Policy

**Version 1.0 — 31 December 2026**

This Privacy Policy explains how **[Platform Operator Legal Name]** (the
"Operator", "we", "us"), as **data controller**, collects, uses, discloses,
protects and retains personal data when you use **Riqtit Savings**, the savings
module of the Riqtit chat platform. It is written to comply with the **Data
Protection Act, 2012 (Act 843)** of the Republic of Ghana and is served in the
app at `/legal/privacy`. It applies together with the
[Riqtit Savings Terms and Conditions](TERMS_AND_CONDITIONS.md) (served at
`/legal/terms`).

Riqtit Savings is an **18+ only** service. We do not knowingly collect or
process the personal data of minors.

---

## 1. Identity and Contact Details of the Data Controller

| | |
|---|---|
| **Data controller** | [Platform Operator Legal Name] |
| **Postal address** | [Registered Address] |
| **General contact** | [Support Email Address] |
| **Data protection contact** | [Data Protection Contact Email] |

If you have a privacy concern that we cannot resolve, you may complain to the
**Data Protection Commission** of Ghana (see Section 11).

## 2. What Data We Collect

### 2.1 Profile data you provide

To use any savings feature you must complete a profile. We collect:

- **Full legal name**
- **Date of birth** (used strictly to enforce the 18+ eligibility rule; an
  under-18 date of birth is rejected and can never be stored)
- **Gender** (`MALE`, `FEMALE` or `PREFER_NOT_TO_SAY`)
- **Country** (ISO 3166-1 alpha-2 country code)
- **Verified mobile number** in E.164 international format (e.g. `+233…`),
  required for Mobile Money payouts
- **City/region** (optional)

### 2.2 Identity data from the chat platform

- Your **Riqtit chat platform account identifier** and **username**, received
  via single sign-on when you use Riqtit Savings. Your chat password and chat
  message content are never accessible to Riqtit Savings.

### 2.3 Google profile data (only if you choose "Continue with Google")

If you sign in to the chat platform with Google, we receive from Google through
the chat platform: your **name**, **email address**, Google's **subject
identifier** for your account, and the **email-verification status** Google
reports. We use this only to create your account record; you must still
complete the mandatory profile fields in Section 2.1.

### 2.4 Ghana Card data — special handling

Where you submit your Ghana Card number for verification, **we do not store the
number itself in any readable form**. We store only a **salted SHA-256 hash**
of the number. The plaintext number is never written to the database, never
appears in logs, and cannot be reconstructed from the hash. The hash is used
exclusively for **identity verification (KYC)** and for **default tracking**,
including **blacklisting a card holder from public groups after a payment
default**. It is never used for any other purpose and is never sold or shared
with merchants or group creators.

### 2.5 Payment metadata (from Paystack)

For every payment (contributions, deposits, payouts, merchant redemptions) our
payment processor **Paystack** processes the transaction and we record the
resulting metadata:

- **Transaction references** (our reference and Paystack's)
- **Authorization tokens** created when you grant a recurring-debit mandate
  (used to replenish your security deposit after a covered missed payment, as
  described in the Terms)
- **Transaction amounts** (recorded as integer pesewas)
- Transaction status and timestamps

We never see or store your card PIN, your Mobile Money PIN, or your full card
number: sensitive instrument data remains with Paystack and your bank or
telecom provider.

### 2.6 Device and audit metadata

For security, dispute resolution and statutory record-keeping we record with
each action: your **IP address**, your **user agent** (browser/app
identification), and **timestamps**. Every user and administrator action on the
platform (signups, profile changes, rule creation, state transitions, payment
and payout events, configuration changes) is recorded in the audit log with
this metadata.

### 2.7 Ledger records

Every money movement generates a **financial ledger record** (double-entry,
denominated in pesewas) identifying the accounts, amounts, direction, timestamp
and the transaction group it belongs to. These records are **append-only and
immutable**: they cannot be edited or deleted — not even by our
administrators.

## 3. Purpose Limitation — Why We Use Each Category

We process each category of data only for the purposes stated below:

| Category | Purposes |
|---|---|
| Profile data (name, date of birth, gender, country, mobile number, optional city/region) | Creating and administering your account; enforcing the strict 18+ eligibility rule; verifying your identity; paying out to your verified Mobile Money number; preventing fraud and multiple identities. |
| Chat platform identifier and username | Linking your savings profile to your signed-in chat identity; posting receipt cards and alerts to you in chat. |
| Google profile data (name, email, subject identifier, email-verification status) | Creating your account record when you use Google sign-in. |
| Ghana Card hash | Identity (KYC) verification; recording payment defaults; enforcing the public-group blacklist after a default. |
| Paystack payment metadata | Confirming payments; executing payouts; honoring recurring-debit mandates you granted; reconciling our ledger against the processor's balance; preventing and investigating payment fraud. |
| Device and audit metadata (IP, user agent, timestamps) | Security; fraud detection; dispute resolution; the immutable record of "every penny and every action" required to operate a financial service; compliance with legal obligations. |
| Ledger records | Recording your balance and every movement of funds; financial reporting and reconciliation; statutory financial record-keeping. |

We do **not** use your data for automated decision-making beyond the automated
missed-payment and default mechanics disclosed in the Terms, and we do **not**
use your data for advertising.

## 4. Legal Basis

Under Act 843 we process your personal data on one or more of the following
grounds: your **consent** (given when you accept these terms and complete your
profile, and when you choose Google sign-in); **performance of a contract**
(the savings services you request); **compliance with a legal obligation**
(financial record-keeping and lawful orders); and our **legitimate interest**
in preventing fraud and abuse of the service. You may withdraw consent for
processing that rests on it, without affecting the lawfulness of processing
already carried out, by contacting us — although withdrawal may prevent us
from providing the service where that processing is necessary for it.

## 5. Disclosure — Processors and Third Parties

We do not sell your personal data, and we do not share it with third parties
for their own marketing purposes. We disclose data only to:

1. **Paystack** — as our payment processor. Paystack processes your payments
   and payouts, including your payment instrument details, under its own
   privacy policy and terms, which we do not control. We share with Paystack
   the transaction data necessary to take your contributions and disburse your
   payouts.
2. **The Riqtit chat platform** — for messaging delivery: your chat identifier
   is used to deliver in-chat receipt cards, alerts and profile-completion
   prompts. Chat message content itself remains in the chat platform's
   messaging store, which Riqtit Savings does not read or modify.
3. **Google** — only when you choose "Continue with Google", in which case your
   authentication with Google is governed by Google's own privacy policy.
4. **Professional advisers, auditors and public authorities** — where necessary
   for legal, regulatory or audit purposes, to the minimum extent required.

Where Paystack or Google involves processing outside Ghana, we rely on those
processors' commitments to protect data transferred internationally, and we
transfer only what is necessary for the purposes above.

## 6. How We Protect Your Data

1. **Encryption of secrets at rest.** Secrets stored in the platform database
   (including the Paystack keys) are encrypted at rest with **AES-256-GCM**
   using a master key that never leaves the server environment.
2. **Encryption in transit.** All connections to the service are over **TLS**.
3. **Immutable records.** Financial ledger records and the audit log are
   append-only: the database itself rejects any attempt to update or delete
   them (`ERR_LEDGER_IMMUTABLE` / `ERR_AUDIT_IMMUTABLE`), so records of every
   action cannot be tampered with, even by insiders.
4. **Hashed Ghana Card numbers.** Stored only as salted SHA-256 hashes
   (Section 2.4).
5. **Access control and least privilege.** Administrative functions require an
   administrative role, are reachable only through authenticated sessions, and
   every administrative action is itself recorded in the audit log. Secrets
   are masked (`__SET__`) in administrative views and API responses.
6. **Isolation.** Riqtit Savings runs as a separate service with its own
   dedicated database, decoupled from the chat platform's messaging data.

## 7. Retention

| Data | Retention |
|---|---|
| Financial ledger records | Retained for the **statutory period applicable to financial records** under Ghanaian law; ledger rows are immutable and are not deleted on account closure. |
| Audit records | Retained for the statutory financial-records period; append-only, not deleted on account closure. |
| Profile data (name, date of birth, gender, country, phone, optional city/region, chat and Google identifiers) | Retained **until your account is closed, plus the statutory retention period** where records must be kept for legal or dispute-resolution purposes. |
| Ghana Card hashes | Retained for as long as the associated verification or default record must be kept (including while a public-group blacklist entry is in force), plus the statutory period. |
| Paystack transaction metadata | Retained with the ledger for the statutory financial-records period. |
| Session data | Session cookies are ephemeral; access logs are retained for security purposes and then deleted per our log-retention schedule. |

When retention periods expire, data is securely deleted or irreversibly
anonymized.

## 8. Your Rights Under Act 843

You have the following rights in respect of your personal data. To exercise
any of them, contact us at **[Data Protection Contact Email]**. We will respond
within a reasonable period and may request information to verify your identity.

1. **Right of access** — to be informed and to obtain confirmation of whether
   we hold personal data about you, and to obtain a copy of that data together
   with the purposes of processing.
2. **Right of rectification** — to have inaccurate personal data corrected.
   Note that identity fields (such as your legal name) may require
   re-verification.
3. **Right to erasure** — to request deletion of your personal data **where
   legally permissible**. Certain records cannot be erased: financial ledger
   records and audit records are immutable and must be retained for the
   statutory period, and Ghana Card hashes linked to a default must be retained
   while the blacklist applies.
4. **Right to object** — to object, on reasonable grounds, to our processing of
   your personal data (including processing based on legitimate interests).
5. **Right to complain** — to lodge a complaint with the **Data Protection
   Commission** of Ghana if you believe we have breached Act 843.

## 9. Cookies and Tracking

Riqtit Savings sets **a single `httpOnly` session cookie** after you sign in,
which authenticates your browser session to the service. The cookie is
essential to provide the service and is not used for tracking. We use **no
third-party tracking or advertising cookies**, and we do not embed third-party
analytics.

## 10. Data Breach Notification

We maintain technical and organizational measures designed to prevent data
breaches. In the event of a breach of security leading to the accidental or
unlawful destruction, loss, alteration, unauthorized disclosure of, or access
to, your personal data, we commit to: contain and assess the breach promptly;
notify the **Data Protection Commission** and affected data subjects where
required under Act 843 and applicable regulations; and take reasonable steps to
mitigate the effects of the breach.

## 11. Complaints

If you believe your personal data has been mishandled, please first contact us
at **[Data Protection Contact Email]** so we can investigate and put things
right. If you remain dissatisfied, you may complain to the Data Protection
Commission of Ghana.

## 12. Changes to This Policy

We may update this Privacy Policy from time to time (for example, when our
service, processors or legal obligations change). The current version is always
available at `/legal/privacy`, with its version and effective date at the top.
Material changes will be announced through the service before they take effect.

---

*© 2026 [Platform Operator Legal Name]. Riqtit Savings is a module of the
Riqtit chat platform. All rights reserved.*

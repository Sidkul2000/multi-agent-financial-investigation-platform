# Fraud Investigation Test Scenarios

Use these realistic fraud scenarios to test the system and demonstrate it in interviews.

## 🚨 Scenario 1: Structuring / Smurfing (Money Laundering)

**Account ID:** `ACC001`
**Transaction IDs:** `TX1001, TX1002, TX1003, TX1004, TX1005`
**Trigger Reason:** Multiple cash deposits just below $10,000 reporting threshold within 48 hours

**Details:**
- 5 deposits: $9,800, $9,500, $9,900, $9,750, $9,850
- All from different branch locations
- Deliberately avoiding CTR (Currency Transaction Report) filing
- Classic structuring pattern to evade BSA/AML detection

---

## 💳 Scenario 2: Account Takeover Fraud

**Account ID:** `ACC002`
**Transaction IDs:** `TX2001, TX2002, TX2003, TX2004`
**Trigger Reason:** Sudden geographic change, device change, and large wire transfers after password reset

**Details:**
- Account accessed from Nigeria after 3 years of US-only access
- New device fingerprint detected
- Password reset via compromised email
- $45,000 wire transfer to cryptocurrency exchange
- $12,000 wire transfer to overseas account
- Victim's typical monthly spending: $3,000

---

## 🏦 Scenario 3: Business Email Compromise (BEC)

**Account ID:** `ACC003`
**Transaction IDs:** `TX3001, TX3002, TX3003`
**Trigger Reason:** Large wire transfer to new vendor with email spoofing indicators

**Details:**
- $275,000 wire transfer to "Invoice Settlement Services LLC"
- Vendor account created 3 days ago
- Email domain similar to legitimate vendor (payabIes.com vs payables.com)
- Transfer requested outside normal approval workflow
- Receiving bank in high-risk jurisdiction

---

## 🔄 Scenario 4: Rapid Movement (Layering)

**Account ID:** `ACC004`
**Transaction IDs:** `TX4001, TX4002, TX4003, TX4004, TX4005, TX4006, TX4007`
**Trigger Reason:** 7 transfers across 4 accounts within 2 hours totaling $180,000

**Details:**
- $180,000 received from gambling site
- Immediately split into 3 transfers ($60K each)
- Moved through shell company accounts
- Final destination: cryptocurrency wallet
- Attempting to obscure source of funds
- Classic layering stage of money laundering

---

## 💰 Scenario 5: Synthetic Identity Fraud

**Account ID:** `ACC005`
**Transaction IDs:** `TX5001, TX5002, TX5003, TX5004`
**Trigger Reason:** New account with inconsistent identity data and immediate large credit utilization

**Details:**
- Account opened 45 days ago
- Mix of real SSN with fake name and address
- $0 activity for 30 days (aging the account)
- Sudden $35,000 balance transfer
- $15,000 cash advance
- Account holder unreachable at listed phone/address
- Credit bureau data inconsistencies

---

## 📊 Scenario 6: Trade-Based Money Laundering

**Account ID:** `ACC006`
**Transaction IDs:** `TX6001, TX6002, TX6003`
**Trigger Reason:** International wire for invoice 300% above market value for goods

**Details:**
- $850,000 payment for "Industrial Textiles"
- Market value for described goods: $280,000
- Over-invoicing scheme
- Exporter and importer share beneficial ownership
- Used to move funds from Colombia to US
- Customs documentation suspicious

---

## 🎰 Scenario 7: Casino Chip Laundering

**Account ID:** `ACC007`
**Transaction IDs:** `TX7001, TX7002, TX7003, TX7004`
**Trigger Reason:** Large cash deposits followed by immediate casino chips purchase and cashout

**Details:**
- $95,000 cash deposit
- Casino chips purchased same day
- Minimal gambling activity (5-10 hands)
- Immediate cashout request
- Pattern repeated weekly
- Using casino to legitimize criminal proceeds

---

## 🏠 Scenario 8: Real Estate Fraud

**Account ID:** `ACC008`
**Transaction IDs:** `TX8001, TX8002, TX8003`
**Trigger Reason:** Multiple high-value real estate purchases with suspected illegal source of funds

**Details:**
- 3 property purchases in 6 months: $890K, $1.2M, $750K
- Account holder declares income: $85K/year
- No mortgage on properties (all-cash)
- Properties rented below market rate
- Suspected narcotics trafficking proceeds
- Using real estate to launder money

---

## 👤 Scenario 9: Elder Financial Abuse

**Account ID:** `ACC009`
**Transaction IDs:** `TX9001, TX9002, TX9003, TX9004, TX9005`
**Trigger Reason:** Unusual large transfers from 82-year-old account holder to recently added joint owner

**Details:**
- Joint owner added 2 weeks ago (caregiver)
- $125,000 in transfers to caregiver's account
- Pattern change: 30 years of minimal activity
- Victim has early-stage dementia (medical records)
- Power of attorney documents appear forged
- Family members unaware of transactions

---

## 💻 Scenario 10: Cryptocurrency Exit Scam

**Account ID:** `ACC010`
**Transaction IDs:** `TX10001, TX10002, TX10003, TX10004`
**Trigger Reason:** Large volume crypto exchange withdrawals following suspicious deposit patterns

**Details:**
- $2.3M received from 47 different depositors
- Marketed as "guaranteed returns crypto fund"
- Sudden mass withdrawal to personal accounts
- Website taken offline
- Classic Ponzi/exit scam pattern
- Victims reporting fraud to FBI

---

## 🎯 Quick Test Scenarios (For Demos)

### Demo 1: Simple Structuring
- **Account:** `ACC101`
- **Transactions:** `TX101, TX102, TX103`
- **Trigger:** Three $9,500 deposits in one day

### Demo 2: Account Takeover
- **Account:** `ACC102`
- **Transactions:** `TX201, TX202`
- **Trigger:** Login from Russia, immediate $50K wire transfer

### Demo 3: BEC Fraud
- **Account:** `ACC103`
- **Transactions:** `TX301`
- **Trigger:** $180K wire to new vendor after CEO email spoof

---

## 📋 How to Use These Scenarios

1. **Copy the details** for any scenario above
2. **Go to your UI** at http://localhost:3000
3. **Click "+ New Investigation"**
4. **Paste the Account ID** into the form
5. **Paste Transaction IDs** (comma-separated)
6. **Paste the Trigger Reason**
7. **Click "Create Investigation"**
8. **Watch the agents work!**

---

## 🎤 Interview Talking Points

When demonstrating these scenarios:

### For Structuring (Scenario 1):
*"This is a classic money laundering technique called structuring or 'smurfing.' The suspect is making multiple deposits just below $10,000 to avoid triggering CTR filing requirements. Our system detects this by analyzing transaction patterns and amounts."*

### For Account Takeover (Scenario 2):
*"Notice the sudden change in access patterns - new location, new device, followed by high-value wire transfers. The ML model flags this as suspicious because it deviates from the account's historical behavior profile."*

### For BEC (Scenario 3):
*"Business Email Compromise is one of the costliest fraud types. The domain spoofing - using a capital 'i' instead of lowercase 'L' - is a classic social engineering tactic. Our system validates vendor information against known entity databases."*

---

## 🔥 Best Scenarios for Interviews

**Most Impressive:**
1. **Scenario 4** (Rapid Movement) - Shows complex transaction tracing
2. **Scenario 2** (Account Takeover) - Shows behavioral analysis
3. **Scenario 3** (BEC) - Shows entity validation

**Easiest to Explain:**
1. **Demo 1** (Simple Structuring) - Clear, simple pattern
2. **Scenario 1** (Structuring) - Well-known fraud type
3. **Scenario 9** (Elder Abuse) - Relatable and clear

---

## ⚠️ Risk Levels You Should See

- **Scenarios 1, 4, 7, 10:** Should flag as **CRITICAL** (clear money laundering)
- **Scenarios 2, 3, 8:** Should flag as **HIGH** (large amounts + suspicious patterns)
- **Scenarios 5, 6, 9:** Should flag as **HIGH-MEDIUM** (strong indicators)

---

## 🧪 Testing Checklist

- [ ] Agent Workflow Viewer shows all 6 agents executing
- [ ] LLM thinking toggle reveals prompts and reasoning
- [ ] Tool calls show the data being analyzed
- [ ] Risk score calculated and displayed
- [ ] Policy violations identified
- [ ] Suspicious patterns detected
- [ ] Final report generated
- [ ] Real-time status updates work

---

**Pro Tip:** Start with Demo 1 for a quick test, then use Scenario 4 (Rapid Movement) for the most impressive interview demonstration!

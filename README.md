# Secure Notes API — AWS Serverless Project

> **Graduation Project** | AWS Solutions Architect – Associate (Manara)  
> **Architecture:** Serverless REST API with Cognito Auth, DynamoDB & WAF  
> **Author:** [Your Name]

---

## Overview

A production-ready serverless REST API that lets authenticated users create and retrieve personal notes. Built on AWS using a fully serverless architecture — no servers to manage, automatic scaling, and pay-per-request pricing.

Users can:
- ✅ Register an account (Cognito)
- ✅ Sign in and receive a JWT token (Cognito)
- ✅ Create a note (POST /notes)
- ✅ List their notes (GET /notes)

---

## Architecture Diagram

![Architecture Diagram](architecture-diagram.png)

```
Internet
    │
    ▼
┌─────────────────────────────────────┐
│          Amazon CloudFront          │  ← CDN / Edge caching
└────────────────┬────────────────────┘
                 │
    ┌────────────┴────────────┐
    │        AWS WAF          │  ← Rate limiting, OWASP rules
    └────────────┬────────────┘
                 │
┌────────────────▼────────────────────┐
│         API Gateway (REST)          │  ← Routes, Cognito authorizer
│   POST /notes  │  GET /notes        │
└──────┬─────────┴──────┬─────────────┘
       │                │
┌──────▼────────────────▼─────────────┐
│         AWS Lambda (Python)         │  ← Business logic
└──────────────────┬──────────────────┘
                   │
┌──────────────────▼──────────────────┐
│            DynamoDB                 │  ← Notes storage
│  PK: userId  │  SK: noteId          │
└─────────────────────────────────────┘

          Amazon Cognito
   ┌──────────────────────────┐
   │  User Pool               │  ← Sign up, sign in, JWT tokens
   │  App Client (no secret)  │
   └──────────────────────────┘
```

---

## AWS Services Used

| Service | Purpose |
|---|---|
| **Amazon Cognito** | User registration, login, and JWT token issuance |
| **API Gateway** | REST API with Cognito JWT authorizer |
| **AWS Lambda** | Python 3.12 handler for business logic |
| **DynamoDB** | NoSQL notes storage (on-demand capacity) |
| **AWS WAF** | Rate limiting and OWASP managed rule set |
| **CloudFront** | CDN edge caching in front of API Gateway |

---

## DynamoDB Table Design

**Table name:** `SecureNotes`

| Attribute | Type | Role |
|---|---|---|
| `userId` | String | Partition Key (from Cognito `sub` claim) |
| `noteId` | String | Sort Key (UUID) |
| `title` | String | Note title |
| `content` | String | Note body |
| `createdAt` | String | ISO 8601 timestamp |

**Key design decision:** Using `userId` as the partition key means every query is automatically scoped to the authenticated user — a user can never read another user's notes, even without extra filtering logic.

---

## API Reference

### Authentication

All endpoints require a Cognito JWT in the `Authorization` header:

```
Authorization: Bearer <id_token>
```

Get the token by calling Cognito's hosted UI or the `InitiateAuth` API.

---

### POST /notes — Create a note

**Request body:**
```json
{
  "title": "My first note",
  "content": "This is the content of my note."
}
```

**Response (201 Created):**
```json
{
  "message": "Note created successfully",
  "noteId": "3f2a1b4c-...",
  "createdAt": "2025-01-15T10:30:00Z"
}
```

**Validation:**
- `title` required, max 200 chars
- `content` required, max 10,000 chars

---

### GET /notes — List notes

**Response (200 OK):**
```json
{
  "count": 2,
  "notes": [
    {
      "noteId": "3f2a1b4c-...",
      "title": "My first note",
      "createdAt": "2025-01-15T10:30:00Z",
      "preview": "This is the content of my note."
    }
  ]
}
```

---

## Setup Guide

### Step 1 — DynamoDB Table

1. Open **DynamoDB** → **Create table**
2. Table name: `SecureNotes`
3. Partition key: `userId` (String)
4. Sort key: `noteId` (String)
5. Capacity mode: **On-demand**
6. Click **Create table**

---

### Step 2 — Lambda Function

1. Open **Lambda** → **Create function**
2. Name: `SecureNotesHandler`
3. Runtime: **Python 3.12**
4. Click **Create function**
5. Paste the code from `lambda_function.py` into the inline editor
6. Click **Deploy**

**IAM Permissions — attach to Lambda's execution role:**

```json
{
  "Effect": "Allow",
  "Action": [
    "dynamodb:PutItem",
    "dynamodb:Query"
  ],
  "Resource": "arn:aws:dynamodb:*:*:table/SecureNotes"
}
```

---

### Step 3 — Cognito User Pool

1. Open **Cognito** → **Create user pool**
2. Provider type: **Cognito user pool**
3. Sign-in option: **Email**
4. Password policy: **Cognito defaults**
5. No MFA (for simplicity)
6. Required attribute: **email**
7. App client:
   - Name: `SecureNotesClient`
   - Auth flow: `ALLOW_USER_PASSWORD_AUTH`, `ALLOW_REFRESH_TOKEN_AUTH`
   - No client secret
8. Note the **User Pool ID** and **App Client ID**

---

### Step 4 — API Gateway

1. Open **API Gateway** → **Create API** → **REST API**
2. Name: `SecureNotesAPI`
3. Create resource `/notes`
4. Add methods:
   - `POST /notes` → Lambda: `SecureNotesHandler`
   - `GET /notes` → Lambda: `SecureNotesHandler`
5. **Authorizer:**
   - Type: Cognito
   - User Pool: select your pool
   - Token source: `Authorization`
   - Attach authorizer to both methods
6. Enable **CORS** on `/notes`
7. **Deploy** → Stage: `prod`
8. Note the **Invoke URL**

---

### Step 5 — WAF

1. Open **WAF & Shield** → **Create web ACL**
2. Resource type: **Amazon API Gateway**
3. Name: `SecureNotesWAF`
4. Add managed rule groups:
   - **AWSManagedRulesCommonRuleSet** (OWASP Top 10)
5. Add custom rule:
   - Type: **Rate-based rule**
   - Rate limit: **100 requests per 5 minutes per IP**
   - Action: Block
6. Associate with your API Gateway stage

---

### Step 6 — CloudFront (Optional but Recommended)

1. Open **CloudFront** → **Create distribution**
2. Origin domain: your API Gateway invoke URL (without `https://`)
3. Origin path: `/prod`
4. Viewer protocol: **Redirect HTTP to HTTPS**
5. Cache policy: **CachingDisabled** (API responses must be fresh)
6. Create distribution and note the CloudFront URL

---

## Testing

### Register a user (Cognito hosted UI or CLI)

```bash
aws cognito-idp sign-up \
  --client-id YOUR_APP_CLIENT_ID \
  --username user@example.com \
  --password "Test@1234" \
  --user-attributes Name=email,Value=user@example.com
```

### Confirm the user

```bash
aws cognito-idp admin-confirm-sign-up \
  --user-pool-id YOUR_USER_POOL_ID \
  --username user@example.com
```

### Get a JWT token

```bash
aws cognito-idp initiate-auth \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id YOUR_APP_CLIENT_ID \
  --auth-parameters USERNAME=user@example.com,PASSWORD="Test@1234"
```

Copy the `IdToken` from the response.

### Create a note

```bash
curl -X POST https://YOUR_API_ID.execute-api.REGION.amazonaws.com/prod/notes \
  -H "Authorization: Bearer YOUR_ID_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Hello AWS", "content": "My first serverless note!"}'
```

### List notes

```bash
curl https://YOUR_API_ID.execute-api.REGION.amazonaws.com/prod/notes \
  -H "Authorization: Bearer YOUR_ID_TOKEN"
```

---

## Security Highlights

| Concern | Solution |
|---|---|
| Unauthenticated access | Cognito JWT authorizer on all routes |
| Cross-user data access | DynamoDB partition key = `userId` (from JWT) |
| SQL injection / XSS | WAF managed rule set (AWSManagedRulesCommonRuleSet) |
| DDoS / brute force | WAF rate-based rule (100 req/5 min per IP) |
| Overprivileged Lambda | IAM role with only `PutItem` + `Query` on `SecureNotes` table |
| Data in transit | HTTPS enforced by CloudFront and API Gateway |

---

## AWS Well-Architected Alignment

- **Security:** Cognito auth, WAF, least-privilege IAM, no hardcoded credentials
- **Reliability:** Serverless = automatic multi-AZ redundancy, no single point of failure
- **Performance Efficiency:** DynamoDB on-demand, CloudFront edge caching
- **Cost Optimization:** Pay-per-request pricing — $0 when idle
- **Operational Excellence:** CloudWatch logs auto-enabled for Lambda and API Gateway

---

## Project Structure

```
aws-secure-notes-api/
│
├── README.md                    ← This file
├── architecture-diagram.png     ← Architecture diagram
├── lambda_function.py           ← Lambda handler (Python 3.12)
└── screenshots/
    ├── 01-dynamodb-table.png    ← DynamoDB table created
    ├── 02-lambda-function.png   ← Lambda function deployed
    ├── 03-cognito-userpool.png  ← Cognito user pool
    ├── 04-apigateway.png        ← API Gateway with authorizer
    ├── 05-waf-rules.png         ← WAF web ACL
    └── 06-api-test.png          ← Successful API test (curl)
```

---

## Learning Outcomes Achieved

- ✅ Token-based authentication with Cognito JWT and API Gateway authorizer
- ✅ DynamoDB table design using partition key for automatic data isolation
- ✅ WAF rate-based rules to protect API from abuse
- ✅ Serverless architecture with automatic scaling and zero server management
- ✅ Least-privilege IAM roles for Lambda
- ✅ CORS configuration for cross-origin access

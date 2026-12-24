# Security Specification — RusaAi Firestore

## 1. Data Invariants
1. **Owner Isolation**: Every document in `tasks`, `workers`, `chats`, `chats/{chatId}/messages`, `projects`, `schedules`, and `audit` carries an immutable `ownerId` equal to `request.auth.uid`.
2. **Verified Identity**: All read and write access requires `request.auth != null && request.auth.token.email_verified == true`. Unauthenticated/public access is completely denied.
3. **No Blanket List**: Every `allow list` rule enforces `resource.data.ownerId == request.auth.uid` on the server side.
4. **Master Gate on Subcollections**: Access to `/chats/{chatId}/messages/{messageId}` checks the parent `/chats/{chatId}` document belongs to `request.auth.uid`.
5. **Immutable Audit Log**: Documents in `audit` are strictly append-only (`update` and `delete` denied).
6. **Terminal Outcome Lock**: Tasks with `status == 'completed'` and `qcStatus == 'lolos'` cannot be modified further by direct client updates.
7. **Strict Timestamps & Schema**: `createdAt == request.time` on create, `updatedAt == request.time` on update, `hasAll` + `hasOnly` key allowlists, regex-hardened IDs, and bounded string sizes matching `firebase-blueprint.json`.

## 2. "Dirty Dozen" Adversarial Payloads (all MUST return `PERMISSION_DENIED`)
1. Unauthenticated `GET /tasks/task-1`
2. Unauthenticated `LIST /tasks`
3. Unverified email (`email_verified: false`) `CREATE /tasks/t1`
4. Identity spoofing: User A creates task with `ownerId: "user-b"`
5. Shadow field injection: User A creates task with extra key `isVerified: true`
6. Cross-user read: User A reads User B's `/projects/p-b`
7. Cross-user list without filter: User A queries `/workers` without `where('ownerId', '==', uidA)`
8. Oversized ID poisoning: `CREATE /tasks/<150-char-id>`
9. Value poisoning: User A updates task `title` to a 500-char string (exceeds `maxLength: 240`)
10. Timestamp spoofing: User A creates task with client-supplied past `createdAt`
11. Audit tampering: User A executes `UPDATE` or `DELETE` on `/audit/a1`
12. Terminal state bypass: User A updates a task already marked `status: 'completed'` and `qcStatus: 'lolos'`

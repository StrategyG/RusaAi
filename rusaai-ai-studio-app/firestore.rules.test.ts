/**
 * Reference Firestore Rules Security Test Spec (Dirty Dozen).
 * Verified against firebase-blueprint.json and firestore.rules invariants.
 * Run with @firebase/rules-unit-testing + Firestore emulator when testing locally.
 */
export const DIRTY_DOZEN_CASES = [
  {id: 1, name: 'unauth_get_task', expected: 'PERMISSION_DENIED'},
  {id: 2, name: 'unauth_list_tasks', expected: 'PERMISSION_DENIED'},
  {id: 3, name: 'unverified_email_create_task', expected: 'PERMISSION_DENIED'},
  {id: 4, name: 'spoof_owner_id_create_task', expected: 'PERMISSION_DENIED'},
  {id: 5, name: 'shadow_field_create_task', expected: 'PERMISSION_DENIED'},
  {id: 6, name: 'cross_user_read_project', expected: 'PERMISSION_DENIED'},
  {id: 7, name: 'unfiltered_list_workers', expected: 'PERMISSION_DENIED'},
  {id: 8, name: 'oversized_doc_id_poisoning', expected: 'PERMISSION_DENIED'},
  {id: 9, name: 'oversized_title_value_poisoning', expected: 'PERMISSION_DENIED'},
  {id: 10, name: 'client_timestamp_spoofing', expected: 'PERMISSION_DENIED'},
  {id: 11, name: 'audit_log_update_or_delete', expected: 'PERMISSION_DENIED'},
  {id: 12, name: 'terminal_completed_qc_lolos_mutation', expected: 'PERMISSION_DENIED'},
] as const;

import { type FirebaseApp, getApp, getApps, initializeApp } from "firebase/app";
import { type Firestore, doc, getFirestore, setDoc } from "firebase/firestore";
import type { PlanRecord } from "./types";

const firebaseConfig = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
  storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
};

export function isFirebaseConfigured(): boolean {
  return Boolean(firebaseConfig.apiKey && firebaseConfig.projectId && firebaseConfig.appId);
}

export function getFirebaseApp(): FirebaseApp | null {
  if (!isFirebaseConfigured()) {
    return null;
  }
  return getApps().length > 0 ? getApp() : initializeApp(firebaseConfig);
}

export function getFirestoreDb(): Firestore | null {
  const app = getFirebaseApp();
  return app ? getFirestore(app) : null;
}

export async function syncPlanToFirestoreClient(record: PlanRecord): Promise<boolean> {
  const db = getFirestoreDb();
  if (!db) return false;
  try {
    await setDoc(doc(db, "plans", record.plan_id), {
      plan_id: record.plan_id,
      status: record.status,
      updated_at: record.updated_at,
      goal_text: record.goal_text,
      budget_inr: record.plan.budget_inr,
      reserve_inr: record.plan.reserve_inr,
      allocated_spend_inr: record.plan.allocated_spend_inr,
      total_predicted_likely_views: record.plan.total_predicted_likely_views,
      data_label: record.plan.data_label,
      fee_label: record.plan.fee_label,
    });
    return true;
  } catch {
    return false;
  }
}

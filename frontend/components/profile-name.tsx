"use client";

import { useEffect, useState } from "react";

import NameForm from "@/components/name-form";
import { api, type Profile } from "@/lib/api";

// The name drop-in play shows under my panels (D25): asked once, kept by the
// API, and changeable. Rooms still ask for a name of their own.
export default function ProfileName() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Profile>("/me/profile")
      .then(setProfile)
      .catch((e) => setError(e instanceof Error ? e.message : "Something went wrong"));
  }, []);

  async function save(name: string) {
    setProfile(await api<Profile>("/me/profile", { name }));
    setEditing(false);
  }

  if (error) return <p className="text-sm text-red-600">{error}</p>;
  if (!profile) return <p className="text-sm text-zinc-500">Loading your name</p>;
  if (profile.name === null || editing) {
    return <NameForm button="Save name" initial={profile.name ?? ""} onSubmit={save} />;
  }
  return (
    <p className="text-sm text-zinc-500">
      Playing as{" "}
      <span className="font-medium text-zinc-900 dark:text-zinc-100">{profile.name}</span>{" "}
      <button type="button" onClick={() => setEditing(true)} className="underline">
        Change
      </button>
    </p>
  );
}

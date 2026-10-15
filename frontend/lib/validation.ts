/** Browser-side form limits. The server applies the same rules
 * (backend/app/utils/validation.py) and returns a clear message if missed. */

export const PHONE_PROPS = {
  type: "tel",
  inputMode: "tel" as const,
  pattern: "(\\+92|0092|0)[0-9 \\-]{9,13}",
  maxLength: 16,
  placeholder: "03001234567",
  title: "Pakistani number like 03001234567",
};

export const CNIC_PROPS = {
  inputMode: "numeric" as const,
  pattern: "[0-9]{5}-?[0-9]{7}-?[0-9]",
  maxLength: 15,
  placeholder: "35202-1234567-1",
  title: "13-digit CNIC like 35202-1234567-1",
};

export const NAME_PROPS = { minLength: 2, maxLength: 120 };

export const PASSWORD_PROPS = {
  type: "password",
  minLength: 8,
  maxLength: 72,
  pattern: "(?=.*[A-Za-z])(?=.*[0-9]).{8,72}",
  title: "At least 8 characters, with letters and numbers",
  autoComplete: "new-password",
};

export const PASSWORD_HINT = "At least 8 characters, with both letters and numbers. Don't use your name or email.";

/** Same rules as the server's password check — returns a problem or null. */
export function passwordProblem(pw: string, email?: string, name?: string): string | null {
  if (pw.length < 8) return "Password must be at least 8 characters";
  if (pw.length > 72) return "Password must be at most 72 characters";
  if (!/[A-Za-z]/.test(pw) || !/[0-9]/.test(pw)) return "Password must contain both letters and numbers";
  const low = pw.toLowerCase();
  const local = (email ?? "").split("@")[0].toLowerCase();
  if (local.length >= 4 && low.includes(local)) return "Password can't contain your email name";
  const n = (name ?? "").toLowerCase().replace(/\s+/g, "");
  if (n.length >= 4 && low.replace(/\s+/g, "").includes(n)) return "Password can't contain your name";
  return null;
}

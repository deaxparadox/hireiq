export type PasswordStrength = {
  score: 0 | 1 | 2 | 3 | 4;
  label: 'Too weak' | 'Weak' | 'Okay' | 'Strong' | 'Very strong';
  issues: string[];
};

export const PASSWORD_MIN_LENGTH = 8;

function hasLower(s: string) {
  return /[a-z]/.test(s);
}

function hasUpper(s: string) {
  return /[A-Z]/.test(s);
}

function hasNumber(s: string) {
  return /\d/.test(s);
}

function hasSymbol(s: string) {
  return /[^A-Za-z0-9]/.test(s);
}

export function getPasswordStrength(password: string): PasswordStrength {
  const p = password ?? '';
  const issues: string[] = [];

  if (p.length < PASSWORD_MIN_LENGTH) issues.push(`Use at least ${PASSWORD_MIN_LENGTH} characters.`);
  if (!hasLower(p) && !hasUpper(p)) issues.push('Add letters (a–z).');
  if (!hasNumber(p)) issues.push('Add a number (0–9).');
  if (!hasSymbol(p)) issues.push('Add a symbol (e.g. !@#$).');

  let score = 0;
  if (p.length >= PASSWORD_MIN_LENGTH) score++;
  if (hasLower(p) || hasUpper(p)) score++;
  if (hasNumber(p)) score++;
  if (hasSymbol(p)) score++;

  const label: PasswordStrength['label'] =
    score <= 0 ? 'Too weak' : score === 1 ? 'Weak' : score === 2 ? 'Okay' : score === 3 ? 'Strong' : 'Very strong';

  return { score: score as PasswordStrength['score'], label, issues };
}

export function isPasswordAcceptable(password: string): boolean {
  const { score } = getPasswordStrength(password);
  // Minimum bar: length + (letters) + number => 3/4
  const p = password ?? '';
  const meetsLength = p.length >= PASSWORD_MIN_LENGTH;
  const meetsLetter = hasLower(p) || hasUpper(p);
  const meetsNumber = hasNumber(p);
  return meetsLength && meetsLetter && meetsNumber && score >= 3;
}


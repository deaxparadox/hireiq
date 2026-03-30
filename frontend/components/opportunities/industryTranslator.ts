// Story 5: lightweight runtime category -> display-industry translator for UI.
// Sprint 3b Story 3: expanded PL-style keys for dominant-job fallback.

const CATEGORY_TO_INDUSTRY: Record<string, string> = {
  software_development: 'Technology',
  engineering: 'Technology',
  it: 'Technology',
  information_technology: 'Technology',
  cybersecurity: 'Technology',
  data_science: 'Technology',
  fintech: 'Financial Services',
  banking: 'Financial Services',
  finance: 'Financial Services',
  accounting: 'Financial Services',
  insurance: 'Financial Services',
  healthcare: 'Healthcare',
  biotechnology: 'Healthcare',
  pharmaceuticals: 'Healthcare',
  medical: 'Healthcare',
  e_commerce: 'Retail',
  retail: 'Retail',
  sales: 'Retail',
  logistics: 'Logistics',
  transportation: 'Logistics',
  manufacturing: 'Manufacturing',
  production: 'Manufacturing',
  education: 'Education',
  training: 'Education',
  consulting: 'Consulting',
  marketing: 'Marketing',
  advertising: 'Marketing',
  media: 'Media',
  entertainment: 'Media',
  legal: 'Legal',
  real_estate: 'Real Estate',
  energy: 'Energy',
  utilities: 'Energy',
  construction: 'Construction',
  agriculture: 'Agriculture',
  hospitality: 'Hospitality',
  food_service: 'Hospitality',
};

export function deriveIndustryDisplay(industry?: string, categories?: string[]): string {
  if (industry && industry.trim()) return industry.trim();
  const firstCategory = categories?.find((c) => c && c.trim());
  if (!firstCategory) return 'Various';
  const key = firstCategory.trim().toLowerCase();
  return CATEGORY_TO_INDUSTRY[key] || firstCategory.replace(/_/g, ' ');
}

/**
 * Sprint 3b Story 3: PRIMARY `companies.industry`, else dominant category from
 * matching jobs (then company.categories), else "Various".
 */
export function displayIndustryForApplyNow(
  industry: string | undefined,
  companyCategories: string[] | undefined,
  jobs: Array<{ categories?: string[] }> | undefined
): string {
  if (industry?.trim()) return industry.trim();
  const counts = new Map<string, number>();
  for (const j of jobs || []) {
    for (const c of j.categories || []) {
      const k = String(c).trim().toLowerCase();
      if (k) counts.set(k, (counts.get(k) || 0) + 1);
    }
  }
  if (counts.size === 0) {
    for (const c of companyCategories || []) {
      const k = String(c).trim().toLowerCase();
      if (k) counts.set(k, (counts.get(k) || 0) + 1);
    }
  }
  if (counts.size === 0) return 'Various';
  const top = [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0];
  return CATEGORY_TO_INDUSTRY[top] || top.replace(/_/g, ' ');
}


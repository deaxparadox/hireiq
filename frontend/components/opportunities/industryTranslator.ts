// Story 5: lightweight runtime category -> display-industry translator for UI.

const CATEGORY_TO_INDUSTRY: Record<string, string> = {
  software_development: 'Technology',
  information_technology: 'Technology',
  cybersecurity: 'Technology',
  data_science: 'Technology',
  fintech: 'Financial Services',
  banking: 'Financial Services',
  insurance: 'Financial Services',
  healthcare: 'Healthcare',
  biotechnology: 'Healthcare',
  pharmaceuticals: 'Healthcare',
  e_commerce: 'Retail',
  retail: 'Retail',
  logistics: 'Logistics',
  manufacturing: 'Manufacturing',
  education: 'Education',
  consulting: 'Consulting',
  marketing: 'Marketing',
};

export function deriveIndustryDisplay(industry?: string, categories?: string[]): string {
  if (industry && industry.trim()) return industry.trim();
  const firstCategory = categories?.find((c) => c && c.trim());
  if (!firstCategory) return 'Various';
  return CATEGORY_TO_INDUSTRY[firstCategory] || firstCategory.replace(/_/g, ' ');
}


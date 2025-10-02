"""
Intelligent Display Service for World-Class 8-Category Company Display System

This service creates contextual, user-friendly display metrics inspired by top job platforms
like LinkedIn and Glassdoor. Instead of raw scores, it provides intelligent indicators,
salary matching, benefit highlights, and status labels.

Categories:
1. Application Experience - Composite score with colored indicator
2. Interview Experience - Star rating with numeric score  
3. Compensation - Salary range with market positioning
4. Benefits - Key benefit highlights
5. Job Stability - Status tag with weighted layoff impact
6. Career Growth - Star rating with descriptive text
7. Work-Life Balance - Flexibility level with indicator
8. Working Language - Language tag display
9. Company Reputation - Star rating from review aggregation
"""

import logging
import statistics
from typing import Dict, Any, Optional, List, Tuple
import re

logger = logging.getLogger(__name__)

class IntelligentDisplayService:
    """Generate world-class display metrics for company information"""
    
    # Weights for composite calculations
    APPLICATION_EXPERIENCE_WEIGHTS = {
        'application_ease_score': 0.25,
        'response_quality_score': 0.25,
        'response_time_score': 0.25,
        'communication_score': 0.25
    }
    
    INTERVIEW_EXPERIENCE_WEIGHTS = {
        'fair_treatment_score': 0.6,
        'communication_score': 0.4
    }
    
    JOB_STABILITY_WEIGHTS = {
        'financial_health_score': 0.25,
        'funding_status': 0.25,
        'recent_layoffs': 0.5  # Higher weight as requested
    }
    
    # Market salary benchmarks (simplified - could be more sophisticated)
    SALARY_BENCHMARKS = {
        'software_engineer': {'junior': 45000, 'mid': 70000, 'senior': 100000},
        'data_scientist': {'junior': 50000, 'mid': 80000, 'senior': 120000},
        'product_manager': {'junior': 60000, 'mid': 90000, 'senior': 130000},
        'designer': {'junior': 40000, 'mid': 65000, 'senior': 95000},
        'default': {'junior': 45000, 'mid': 70000, 'senior': 100000}
    }
    
    # Premium benefits that get highlighted
    PREMIUM_BENEFITS = [
        'equity', 'stock_options', 'learning_budget', 'parental_leave',
        'healthcare', 'dental', 'vision', 'retirement', '401k', 'pension',
        'flexible_working', 'remote_work', 'unlimited_pto', 'sabbatical'
    ]
    
    # Overall Company Score Weights (based on job seeker research priorities)
    OVERALL_SCORE_WEIGHTS = {
        'compensation': 0.25,        # Most important - salary/benefits
        'job_stability': 0.20,       # Security/layoff risk  
        'work_life_balance': 0.15,   # Flexibility/remote work
        'career_growth': 0.15,       # Learning/advancement
        'company_sentiment': 0.10,   # Employee satisfaction
        'application_experience': 0.08,  # Application process
        'interview_experience': 0.07     # Interview process
        # Benefits included in compensation weight
    }
    
    @staticmethod
    def generate_star_display(score: float) -> str:
        """Generate star display for numeric scores"""
        full_stars = int(score)
        half_star = (score - full_stars) >= 0.5
        empty_stars = 5 - full_stars - (1 if half_star else 0)
        
        stars = "⭐" * full_stars
        if half_star:
            stars += "⭐"  # For simplicity, using full star for half
        stars += "☆" * empty_stars
        
        return stars
    
    @staticmethod
    def get_color_indicator(score: float, thresholds: Dict[str, float] = None) -> str:
        """Get color indicator based on score"""
        if thresholds is None:
            thresholds = {'excellent': 4.5, 'good': 4.0, 'average': 3.0}
        
        if score >= thresholds['excellent']:
            return 'blue'  # Excellent
        elif score >= thresholds['good']:
            return 'green'  # Good
        elif score >= thresholds['average']:
            return 'yellow'  # Average
        else:
            return 'red'  # Poor
    
    @staticmethod
    def calculate_application_experience(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate Application Experience display metrics
        Returns: {"score": 3.8, "indicator": "yellow", "display": "3.8/5"}
        """
        try:
            scores = []
            
            for field, weight in IntelligentDisplayService.APPLICATION_EXPERIENCE_WEIGHTS.items():
                value = company.get(field, 3.0)  # Default to neutral
                if isinstance(value, (int, float)) and value > 0:
                    scores.append(value * weight)
                else:
                    scores.append(3.0 * weight)
            
            composite_score = sum(scores) if scores else 3.0
            indicator = IntelligentDisplayService.get_color_indicator(composite_score)
            
            return {
                'score': round(composite_score, 1),
                'indicator': indicator,
                'display': f"{composite_score:.1f}/5",
                'confidence': 'actual' if any(company.get(field) for field in IntelligentDisplayService.APPLICATION_EXPERIENCE_WEIGHTS.keys()) else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error calculating application experience: {e}")
            return {
                'score': 3.0,
                'indicator': 'yellow',
                'display': '3.0/5',
                'confidence': 'estimated'
            }
    
    @staticmethod
    def calculate_interview_experience(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate Interview Experience display metrics
        Returns: {"score": 3.8, "stars": "⭐⭐⭐⭐☆", "display": "3.8/5"}
        """
        try:
            scores = []
            
            for field, weight in IntelligentDisplayService.INTERVIEW_EXPERIENCE_WEIGHTS.items():
                value = company.get(field, 3.0)
                if isinstance(value, (int, float)) and value > 0:
                    scores.append(value * weight)
                else:
                    scores.append(3.0 * weight)
            
            composite_score = sum(scores) if scores else 3.0
            stars = IntelligentDisplayService.generate_star_display(composite_score)
            
            return {
                'score': round(composite_score, 1),
                'stars': stars,
                'display': f"{composite_score:.1f}/5",
                'confidence': 'actual' if any(company.get(field) for field in IntelligentDisplayService.INTERVIEW_EXPERIENCE_WEIGHTS.keys()) else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error calculating interview experience: {e}")
            return {
                'score': 3.0,
                'stars': '⭐⭐⭐☆☆',
                'display': '3.0/5',
                'confidence': 'estimated'
            }
    
    @staticmethod
    def analyze_compensation(company: Dict[str, Any], user_profile: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyze compensation with salary range matching
        Returns: {"range": "€65K-85K", "indicator": "green", "level": "above_market"}
        """
        try:
            salary_ranges = company.get('salary_ranges', {})
            if not salary_ranges or not isinstance(salary_ranges, dict):
                return {
                    'range': 'Not disclosed',
                    'indicator': 'gray',
                    'level': 'unknown',
                    'confidence': 'none'
                }
            
            # Try to match user's role or pick most relevant
            user_role = None
            if user_profile:
                user_role = str(user_profile.get('current_role', '')).lower()
            
            # Find best matching salary range
            best_match = None
            if user_role:
                # Look for role match
                for role, range_data in salary_ranges.items():
                    if any(keyword in role.lower() for keyword in user_role.split()):
                        best_match = range_data
                        break
            
            # If no match, pick first available or highest paying
            if not best_match:
                if salary_ranges:
                    # Pick highest paying role
                    best_match = max(salary_ranges.values(), 
                                   key=lambda x: x.get('max', 0) if isinstance(x, dict) else 0)
            
            if not best_match or not isinstance(best_match, dict):
                return {
                    'range': 'Range available',
                    'indicator': 'yellow',
                    'level': 'market_rate',
                    'confidence': 'low'
                }
            
            # Format salary range
            currency = best_match.get('currency', 'USD')
            min_sal = best_match.get('min', 0)
            max_sal = best_match.get('max', 0)
            
            if min_sal and max_sal:
                # Format currency symbol
                currency_symbol = {'USD': '$', 'EUR': '€', 'GBP': '£'}.get(currency, currency)
                
                # Format in K if over 1000
                if min_sal >= 1000:
                    min_display = f"{min_sal//1000}K"
                else:
                    min_display = str(min_sal)
                
                if max_sal >= 1000:
                    max_display = f"{max_sal//1000}K"
                else:
                    max_display = str(max_sal)
                
                range_display = f"{currency_symbol}{min_display}-{max_display}"
                
                # Determine market position (simplified logic)
                avg_salary = (min_sal + max_sal) / 2
                
                # This would ideally use real market data
                if avg_salary >= 90000:
                    level = 'above_market'
                    indicator = 'green'
                elif avg_salary >= 60000:
                    level = 'market_rate'
                    indicator = 'yellow'
                else:
                    level = 'below_market'
                    indicator = 'red'
                
                return {
                    'range': range_display,
                    'indicator': indicator,
                    'level': level,
                    'confidence': 'actual'
                }
            
            return {
                'range': 'Competitive',
                'indicator': 'yellow',
                'level': 'market_rate',
                'confidence': 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error analyzing compensation: {e}")
            return {
                'range': 'Not available',
                'indicator': 'gray',
                'level': 'unknown',
                'confidence': 'none'
            }
    
    @staticmethod
    def extract_benefit_highlights(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract key benefit highlights
        Returns: {"highlights": ["Health", "Learning Budget", "Equity"], "count": 8}
        """
        try:
            employee_benefits = company.get('employee_benefits', {})
            perks = company.get('perks', [])
            
            highlights = []
            total_count = 0
            
            # Process structured benefits
            if isinstance(employee_benefits, dict):
                for benefit, value in employee_benefits.items():
                    if value:  # If benefit is available
                        total_count += 1
                        # Map technical names to user-friendly names
                        friendly_name = {
                            'healthcare': 'Health Insurance',
                            'learning_budget': 'Learning Budget',
                            'equity': 'Equity/Stock Options',
                            'stock_options': 'Stock Options',
                            'parental_leave': 'Parental Leave',
                            'flexible_working': 'Flexible Working',
                            'remote_work': 'Remote Work',
                            'unlimited_pto': 'Unlimited PTO',
                            'dental': 'Dental',
                            'vision': 'Vision',
                            'retirement': 'Retirement Plan',
                            '401k': '401(k)',
                            'pension': 'Pension'
                        }.get(benefit.lower(), benefit.replace('_', ' ').title())
                        
                        # Prioritize premium benefits
                        if benefit.lower() in IntelligentDisplayService.PREMIUM_BENEFITS:
                            highlights.insert(0, friendly_name)
                        else:
                            highlights.append(friendly_name)
            
            # Process perks list
            if isinstance(perks, list):
                for perk in perks:
                    if isinstance(perk, str) and perk not in highlights:
                        total_count += 1
                        if len(highlights) < 4:  # Limit to top 4
                            highlights.append(perk.title())
            
            # Limit to top 3-4 highlights
            highlights = highlights[:4]
            
            if not highlights:
                highlights = ['Standard benefits']
                total_count = 1
            
            return {
                'highlights': highlights,
                'count': total_count,
                'confidence': 'actual' if employee_benefits or perks else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error extracting benefit highlights: {e}")
            return {
                'highlights': ['Benefits available'],
                'count': 1,
                'confidence': 'estimated'
            }
    
    @staticmethod
    def analyze_job_stability(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze job stability with layoff weighting
        Returns: {"status": "Stable", "indicator": "blue", "confidence": "high"}
        """
        try:
            # Get component scores
            financial_health = company.get('financial_health_score', 3.0)
            funding_status = company.get('funding_status', {})
            recent_layoffs = company.get('recent_layoffs', {})
            
            # Analyze layoffs (highest weight)
            layoff_impact = 0
            if isinstance(recent_layoffs, dict):
                has_layoffs = recent_layoffs.get('has_layoffs', False)
                if has_layoffs:
                    layoff_impact = -2  # Major negative impact
                else:
                    layoff_impact = 1   # Positive stability indicator
            
            # Analyze funding
            funding_score = 0
            if isinstance(funding_status, dict):
                funding_type = str(funding_status.get('type', '')).lower()
                runway = str(funding_status.get('runway', '')).lower()
                
                if funding_type == 'public' or '3+ years' in runway:
                    funding_score = 2
                elif '2+ years' in runway:
                    funding_score = 1
                elif '1+ years' in runway:
                    funding_score = 0
                else:
                    funding_score = -1
            
            # Calculate weighted stability score
            stability_score = (
                financial_health * IntelligentDisplayService.JOB_STABILITY_WEIGHTS['financial_health_score'] +
                funding_score * IntelligentDisplayService.JOB_STABILITY_WEIGHTS['funding_status'] +
                layoff_impact * IntelligentDisplayService.JOB_STABILITY_WEIGHTS['recent_layoffs']
            )
            
            # Determine status and indicator
            if layoff_impact == -2:  # Recent layoffs override everything
                if stability_score < -1:
                    status = "High Risk"
                    indicator = "red"
                else:
                    status = "Caution"
                    indicator = "yellow"
            elif stability_score >= 2.5:
                status = "Very Stable"
                indicator = "blue"
            elif stability_score >= 1.5:
                status = "Stable"
                indicator = "green"
            elif stability_score >= 0.5:
                status = "Moderate"
                indicator = "yellow"
            else:
                status = "Uncertain"
                indicator = "red"
            
            confidence = "high" if recent_layoffs or funding_status else "medium"
            
            return {
                'status': status,
                'indicator': indicator,
                'confidence': confidence,
                'score': round(max(1.0, min(5.0, stability_score + 3)), 1)  # Convert to 1-5 scale
            }
            
        except Exception as e:
            logger.error(f"Error analyzing job stability: {e}")
            return {
                'status': 'Unknown',
                'indicator': 'gray',
                'confidence': 'low',
                'score': 3.0
            }
    
    @staticmethod
    def analyze_career_growth(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze career growth from text fields
        Returns: {"score": 4.0, "stars": "⭐⭐⭐⭐☆", "description": "Clear paths"}
        """
        try:
            career_growth = company.get('career_growth', '')
            learning_development = company.get('learning_development', '')
            
            # Combine text for analysis
            combined_text = f"{career_growth} {learning_development}".lower()
            
            # Growth indicators with weights
            growth_indicators = {
                'structured': 1.0,
                'clear': 0.8,
                'mentorship': 0.9,
                'promotion': 0.8,
                'advancement': 0.7,
                'learning': 0.6,
                'training': 0.6,
                'development': 0.5,
                'conference': 0.5,
                'budget': 0.7,
                'pathway': 0.8,
                'opportunity': 0.4
            }
            
            # Calculate score based on indicators
            score = 3.0  # Base score
            found_indicators = []
            
            for indicator, weight in growth_indicators.items():
                if indicator in combined_text:
                    score += weight * 0.5  # Boost score
                    found_indicators.append(indicator)
            
            # Cap at 5.0
            score = min(5.0, score)
            
            # Generate description
            if 'structured' in found_indicators or 'clear' in found_indicators:
                description = "Clear paths"
            elif 'mentorship' in found_indicators:
                description = "Mentorship available"
            elif 'learning' in found_indicators or 'training' in found_indicators:
                description = "Learning focused"
            elif 'opportunity' in found_indicators:
                description = "Growth opportunities"
            elif found_indicators:
                description = "Development support"
            else:
                description = "Standard growth"
            
            stars = IntelligentDisplayService.generate_star_display(score)
            
            return {
                'score': round(score, 1),
                'stars': stars,
                'description': description,
                'confidence': 'actual' if career_growth or learning_development else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error analyzing career growth: {e}")
            return {
                'score': 3.0,
                'stars': '⭐⭐⭐☆☆',
                'description': 'Standard growth',
                'confidence': 'estimated'
            }
    
    @staticmethod
    def analyze_work_life_balance(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze work-life balance
        Returns: {"level": "High Flexibility", "indicator": "green"}
        """
        try:
            flexibility = str(company.get('flexibility', '')).lower()
            work_env_type = str(company.get('work_env_type', '')).lower()
            
            # Determine level and indicator
            if flexibility == 'high':
                if 'remote' in work_env_type:
                    level = "Excellent Flexibility"
                    indicator = "blue"
                elif 'hybrid' in work_env_type:
                    level = "High Flexibility"
                    indicator = "green"
                else:
                    level = "Good Flexibility"
                    indicator = "green"
            elif flexibility == 'medium':
                if 'hybrid' in work_env_type:
                    level = "Good Balance"
                    indicator = "yellow"
                else:
                    level = "Moderate Flexibility"
                    indicator = "yellow"
            elif flexibility == 'low':
                level = "Limited Flexibility"
                indicator = "red"
            else:
                # Infer from work_env_type only
                if 'remote' in work_env_type:
                    level = "Remote Work"
                    indicator = "green"
                elif 'hybrid' in work_env_type:
                    level = "Hybrid Work"
                    indicator = "green"
                elif 'onsite' in work_env_type:
                    level = "Onsite Work"
                    indicator = "yellow"
                else:
                    level = "Standard Balance"
                    indicator = "yellow"
            
            return {
                'level': level,
                'indicator': indicator,
                'confidence': 'actual' if flexibility or work_env_type else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error analyzing work-life balance: {e}")
            return {
                'level': 'Standard Balance',
                'indicator': 'yellow',
                'confidence': 'estimated'
            }
    
    @staticmethod
    def format_working_languages(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format working languages for display
        Returns: {"languages": ["English", "Dutch"]}
        """
        try:
            working_language = company.get('working_language', [])
            
            if isinstance(working_language, str):
                languages = [working_language]
            elif isinstance(working_language, list):
                languages = working_language
            else:
                languages = ['English']  # Default
            
            # Clean up language names
            clean_languages = []
            for lang in languages:
                if isinstance(lang, str):
                    clean_languages.append(lang.strip().title())
            
            if not clean_languages:
                clean_languages = ['English']
            
            return {
                'languages': clean_languages,
                'confidence': 'actual' if working_language else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error formatting working languages: {e}")
            return {
                'languages': ['English'],
                'confidence': 'estimated'
            }
    
    @staticmethod
    def calculate_company_reputation(company: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate company reputation from reviews
        Returns: {"score": 4.2, "stars": "⭐⭐⭐⭐☆", "display": "4.2/5"}
        """
        try:
            review_scores = company.get('review_scores', {})
            
            if not review_scores or not isinstance(review_scores, dict):
                return {
                    'score': 3.0,
                    'stars': '⭐⭐⭐☆☆',
                    'display': '3.0/5',
                    'confidence': 'estimated'
                }
            
            # Calculate average score
            valid_scores = []
            for platform, score in review_scores.items():
                if isinstance(score, (int, float)) and 0 <= score <= 5:
                    valid_scores.append(score)
            
            if valid_scores:
                avg_score = statistics.mean(valid_scores)
                stars = IntelligentDisplayService.generate_star_display(avg_score)
                
                return {
                    'score': round(avg_score, 1),
                    'stars': stars,
                    'display': f"{avg_score:.1f}/5",
                    'platform_count': len(valid_scores),
                    'confidence': 'actual'
                }
            
            return {
                'score': 3.0,
                'stars': '⭐⭐⭐☆☆',
                'display': '3.0/5',
                'confidence': 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error calculating company reputation: {e}")
            return {
                'score': 3.0,
                'stars': '⭐⭐⭐☆☆',
                'display': '3.0/5',
                'confidence': 'estimated'
            }
    
    @staticmethod
    def calculate_overall_company_score(display_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate weighted overall company score from all metrics
        Returns: {"score": 4.2, "grade": "A-", "indicator": "green", "breakdown": {...}}
        """
        try:
            # Extract scores from each category
            component_scores = {}
            
            # Application Experience
            component_scores['application_experience'] = display_metrics.get('application_experience', {}).get('score', 3.0)
            
            # Interview Experience  
            component_scores['interview_experience'] = display_metrics.get('interview_experience', {}).get('score', 3.0)
            
            # Compensation (convert level to score)
            comp_level = display_metrics.get('compensation', {}).get('level', 'market_rate')
            comp_score = {'above_market': 4.5, 'market_rate': 3.5, 'below_market': 2.5, 'unknown': 3.0}.get(comp_level, 3.0)
            component_scores['compensation'] = comp_score
            
            # Job Stability (convert from 1-5 scale score)
            component_scores['job_stability'] = display_metrics.get('job_stability', {}).get('score', 3.0)
            
            # Career Growth
            component_scores['career_growth'] = display_metrics.get('career_growth', {}).get('score', 3.0)
            
            # Work-Life Balance (convert level to score)
            wlb_level = display_metrics.get('work_life_balance', {}).get('level', 'Standard Balance')
            wlb_score = 4.5 if 'Excellent' in wlb_level else \
                       4.0 if 'High' in wlb_level else \
                       3.5 if 'Good' in wlb_level else \
                       3.0 if 'Moderate' in wlb_level else \
                       2.5 if 'Limited' in wlb_level else 3.0
            component_scores['work_life_balance'] = wlb_score
            
            # Company Sentiment (reputation)
            component_scores['company_sentiment'] = display_metrics.get('company_reputation', {}).get('score', 3.0)
            
            # Calculate weighted average
            weighted_sum = 0
            total_weight = 0
            
            for category, weight in IntelligentDisplayService.OVERALL_SCORE_WEIGHTS.items():
                if category in component_scores:
                    weighted_sum += component_scores[category] * weight
                    total_weight += weight
            
            # Calculate final score
            overall_score = weighted_sum / total_weight if total_weight > 0 else 3.0
            overall_score = max(1.0, min(5.0, overall_score))  # Clamp to 1-5 range
            
            # Determine grade and indicator
            if overall_score >= 4.5:
                grade = "A+"
                indicator = "blue"
                label = "Exceptional"
            elif overall_score >= 4.0:
                grade = "A"
                indicator = "green"
                label = "Excellent"
            elif overall_score >= 3.5:
                grade = "B+"
                indicator = "green"
                label = "Very Good"
            elif overall_score >= 3.0:
                grade = "B"
                indicator = "yellow"
                label = "Good"
            elif overall_score >= 2.5:
                grade = "C+"
                indicator = "yellow"
                label = "Fair"
            elif overall_score >= 2.0:
                grade = "C"
                indicator = "red"
                label = "Below Average"
            else:
                grade = "D"
                indicator = "red"
                label = "Poor"
            
            return {
                'score': round(overall_score, 1),
                'grade': grade,
                'label': label,
                'indicator': indicator,
                'display': f"{overall_score:.1f}/5",
                'breakdown': component_scores,
                'confidence': 'actual' if len(component_scores) >= 6 else 'estimated'
            }
            
        except Exception as e:
            logger.error(f"Error calculating overall company score: {e}")
            return {
                'score': 3.0,
                'grade': 'B',
                'label': 'Good',
                'indicator': 'yellow',
                'display': '3.0/5',
                'confidence': 'estimated'
            }

    @staticmethod
    def generate_display_metrics(company: Dict[str, Any], user_profile: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generate complete display metrics for a company
        Returns the full display_metrics structure for API response
        """
        try:
            logger.info(f"Generating display metrics for {company.get('name', 'Unknown Company')}")
            
            display_metrics = {
                'application_experience': IntelligentDisplayService.calculate_application_experience(company),
                'interview_experience': IntelligentDisplayService.calculate_interview_experience(company),
                'compensation': IntelligentDisplayService.analyze_compensation(company, user_profile),
                'benefits': IntelligentDisplayService.extract_benefit_highlights(company),
                'job_stability': IntelligentDisplayService.analyze_job_stability(company),
                'career_growth': IntelligentDisplayService.analyze_career_growth(company),
                'work_life_balance': IntelligentDisplayService.analyze_work_life_balance(company),
                'working_language': IntelligentDisplayService.format_working_languages(company),
                'company_reputation': IntelligentDisplayService.calculate_company_reputation(company)
            }
            
            # Calculate overall company score
            display_metrics['overall_score'] = IntelligentDisplayService.calculate_overall_company_score(display_metrics)
            
            logger.info(f"Successfully generated display metrics for {company.get('name')} - Overall Score: {display_metrics['overall_score']['grade']}")
            return display_metrics
            
        except Exception as e:
            logger.error(f"Error generating display metrics: {e}")
            # Return default metrics
            return {
                'application_experience': {'score': 3.0, 'indicator': 'yellow', 'display': '3.0/5'},
                'interview_experience': {'score': 3.0, 'stars': '⭐⭐⭐☆☆', 'display': '3.0/5'},
                'compensation': {'range': 'Not available', 'indicator': 'gray', 'level': 'unknown'},
                'benefits': {'highlights': ['Benefits available'], 'count': 1},
                'job_stability': {'status': 'Unknown', 'indicator': 'gray', 'confidence': 'low'},
                'career_growth': {'score': 3.0, 'stars': '⭐⭐⭐☆☆', 'description': 'Standard growth'},
                'work_life_balance': {'level': 'Standard Balance', 'indicator': 'yellow'},
                'working_language': {'languages': ['English']},
                'company_reputation': {'score': 3.0, 'stars': '⭐⭐⭐☆☆', 'display': '3.0/5'},
                'overall_score': {'score': 3.0, 'grade': 'B', 'label': 'Good', 'indicator': 'yellow', 'display': '3.0/5', 'confidence': 'estimated'}
            }
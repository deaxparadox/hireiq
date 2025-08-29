-- database/custom_enhanced_data.sql
-- Custom enhanced sample data for YOUR specific 10 companies
-- Based on actual company data from your Supabase database

-- ============================================
-- ENHANCED DATA FOR YOUR EXISTING COMPANIES
-- ============================================

-- Adyen - Global Payment Platform (Amsterdam, Netherlands)
UPDATE companies 
SET 
    culture_keywords = ARRAY['collaborative', 'diverse', 'data-driven', 'global-mindset', 'innovation-focused'],
    employee_benefits = '{
        "healthcare": true, 
        "dental": true, 
        "visa_support": true, 
        "learning_budget": 2000, 
        "paid_leave_days": 25,
        "pension": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 4.2, "blind": 4.0, "kununu": 4.1}'::jsonb,
    mission_statement = 'We help businesses achieve their ambitions faster by removing barriers to payments and financial services',
    
    common_roles = ARRAY['Software Engineer', 'Data Scientist', 'Product Manager', 'DevOps Engineer', 'Risk Analyst', 'Payment Specialist'],
    salary_ranges = '{
        "Software Engineer": {"min": 70000, "max": 110000, "currency": "EUR"},
        "Senior Software Engineer": {"min": 90000, "max": 130000, "currency": "EUR"},
        "Data Scientist": {"min": 75000, "max": 115000, "currency": "EUR"}
    }'::jsonb,
    career_growth = 'rapid',
    learning_development = 'Generous learning budget, internal tech talks, conference attendance, mentorship programs',
    
    esg_score = 8.5,
    diversity_inclusion = '{
        "women_in_tech": "35%", 
        "leadership_diversity": "40%", 
        "inclusion_score": 8.2,
        "programs": ["unconscious bias training", "diversity hiring", "mentorship"]
    }'::jsonb,
    impact_summary = 'Enabling global commerce and financial inclusion through innovative payment technology',
    
    hiring_process = ARRAY['Technical phone screen', 'Coding assessment', 'System design interview', 'Cultural fit interview', 'Reference check'],
    interview_experience_rating = 4.1,
    
    perks = ARRAY['Free lunch', 'Gym membership', 'Mental health support', 'Company retreats', 'Flexible hours', 'Home office setup'],
    
    tech_stack = ARRAY['Java', 'Python', 'Kubernetes', 'AWS', 'PostgreSQL', 'Apache Kafka', 'React', 'Docker'],
    engineering_culture = ARRAY['Agile', 'DevOps', 'Test-driven development', 'Code reviews', 'Continuous deployment'],
    
    faq_links = ARRAY['https://careers.adyen.com/faq', 'https://www.adyen.com/about/our-culture'],
    profile_fit_tags = ARRAY['Mid-level friendly', 'International environment', 'Fintech experience preferred', 'Growth mindset'],
    
    remote_policy = 'Hybrid with 2-3 days in office, full remote for certain roles',
    relocation_support = 'visa_sponsorship',
    
    news_links = '[
        {"title": "Adyen announces Q4 2024 results", "url": "https://investors.adyen.com", "date": "2024-02-15"},
        {"title": "Adyen expands in Asia-Pacific", "url": "https://adyen.com/news", "date": "2024-01-10"}
    ]'::jsonb
WHERE name = 'Adyen';

-- Booking.com - Travel Technology Platform (Amsterdam, Netherlands)
UPDATE companies 
SET 
    culture_keywords = ARRAY['global', 'travel-passionate', 'data-driven', 'customer-focused', 'diverse'],
    employee_benefits = '{
        "healthcare": true, 
        "travel_discounts": "extensive", 
        "learning_budget": 2500, 
        "paid_leave_days": 25,
        "relocation_support": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 4.0, "blind": 3.8, "kununu": 4.0}'::jsonb,
    mission_statement = 'To make it easier for everyone to experience the world',
    
    common_roles = ARRAY['Software Engineer', 'Data Scientist', 'Product Manager', 'UX Designer', 'Data Analyst', 'Site Reliability Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 65000, "max": 105000, "currency": "EUR"},
        "Senior Data Scientist": {"min": 80000, "max": 120000, "currency": "EUR"},
        "Product Manager": {"min": 75000, "max": 115000, "currency": "EUR"}
    }'::jsonb,
    career_growth = 'structured',
    learning_development = 'Internal bootcamps, conference budget, cross-team rotations, leadership development',
    
    esg_score = 7.8,
    diversity_inclusion = '{
        "women_in_tech": "32%", 
        "nationality_diversity": "150+ nationalities",
        "programs": ["inclusive hiring", "diversity mentoring", "unconscious bias training"]
    }'::jsonb,
    impact_summary = 'Connecting people to travel experiences and supporting sustainable tourism worldwide',
    
    hiring_process = ARRAY['Recruiter screening', 'Technical assessment', 'Technical interview', 'Behavioral interview', 'Team fit discussion'],
    interview_experience_rating = 3.9,
    
    perks = ARRAY['Travel discounts', 'Free lunch', 'Gym access', 'Flexible hours', 'International mobility', 'Learning stipend'],
    
    tech_stack = ARRAY['Python', 'Java', 'React', 'Machine Learning', 'Scala', 'Kubernetes', 'AWS', 'Apache Spark'],
    engineering_culture = ARRAY['Data-driven decisions', 'A/B testing', 'Continuous delivery', 'Agile', 'Cross-functional teams'],
    
    faq_links = ARRAY['https://careers.booking.com', 'https://workingatbooking.com'],
    profile_fit_tags = ARRAY['Travel enthusiasts', 'Data-minded', 'International experience', 'Scale-focused'],
    
    remote_policy = 'Hybrid with flexible days, some fully remote roles available',
    relocation_support = 'yes',
    
    news_links = '[
        {"title": "Booking.com sustainability initiatives", "url": "https://booking.com/news", "date": "2024-02-08"},
        {"title": "Q4 travel trends report", "url": "https://booking.com/articles", "date": "2024-01-20"}
    ]'::jsonb
WHERE name = 'Booking.com';

-- Spotify - Music Streaming Platform (Stockholm, Sweden)
UPDATE companies 
SET 
    culture_keywords = ARRAY['creative', 'music-loving', 'innovative', 'collaborative', 'diverse', 'data-driven'],
    employee_benefits = '{
        "healthcare": true, 
        "parental_leave": "6_months", 
        "spotify_premium": "free", 
        "learning_budget": 3000, 
        "wellness_allowance": 1000
    }'::jsonb,
    work_env_type = 'flexible',
    review_scores = '{"glassdoor": 4.4, "blind": 4.2, "trustpilot": 4.3}'::jsonb,
    mission_statement = 'To unlock the potential of human creativity by giving a million creative artists the opportunity to live off their art',
    
    common_roles = ARRAY['Software Engineer', 'Data Scientist', 'Product Designer', 'Machine Learning Engineer', 'Content Strategist', 'Backend Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 600000, "max": 900000, "currency": "SEK"},
        "Senior Data Scientist": {"min": 700000, "max": 1000000, "currency": "SEK"},
        "ML Engineer": {"min": 650000, "max": 950000, "currency": "SEK"}
    }'::jsonb,
    career_growth = 'structured',
    learning_development = 'Internal university, conference budget, skill-based learning paths, innovation time, creative sabbaticals',
    
    esg_score = 7.9,
    diversity_inclusion = '{
        "women_in_engineering": "30%", 
        "underrepresented_minorities": "25%", 
        "programs": ["LGBTQ+ employee resource groups", "inclusive design training", "diversity hiring"]
    }'::jsonb,
    impact_summary = 'Democratizing music discovery and supporting artists worldwide through technology',
    
    hiring_process = ARRAY['Recruiter call', 'Technical assessment', 'Technical interview', 'Design/behavioral interview', 'Team fit interview'],
    interview_experience_rating = 4.3,
    
    perks = ARRAY['Free Spotify Premium', 'Music equipment discount', 'Concert tickets', 'Creative sabbaticals', 'Flexible PTO'],
    
    tech_stack = ARRAY['Python', 'Java', 'Scala', 'React', 'TensorFlow', 'Google Cloud Platform', 'BigQuery', 'Apache Beam'],
    engineering_culture = ARRAY['Data-driven decisions', 'A/B testing', 'Microservices', 'Continuous deployment', 'Innovation sprints', 'Agile squads'],
    
    faq_links = ARRAY['https://lifeatspotify.com', 'https://engineering.atspotify.com'],
    profile_fit_tags = ARRAY['Creative technologists', 'Music enthusiasts', 'Data-driven mindset', 'Global impact', 'Innovation-focused'],
    
    remote_policy = 'Work from anywhere - fully flexible location policy',
    relocation_support = 'yes',
    
    news_links = '[
        {"title": "Spotify introduces AI DJ feature", "url": "https://newsroom.spotify.com", "date": "2024-02-20"},
        {"title": "Spotify reaches 500M users milestone", "url": "https://investors.spotify.com", "date": "2024-01-25"}
    ]'::jsonb
WHERE name = 'Spotify';

-- Tesla - Electric Vehicle & Clean Energy (Austin, TX, USA)
UPDATE companies 
SET 
    culture_keywords = ARRAY['mission-driven', 'innovative', 'fast-paced', 'challenging', 'cutting-edge', 'sustainability-focused'],
    employee_benefits = '{
        "healthcare": true, 
        "stock_options": true, 
        "employee_discount": "vehicle_discount", 
        "commuter_benefits": true,
        "on_site_medical": true
    }'::jsonb,
    work_env_type = 'onsite',
    review_scores = '{"glassdoor": 3.6, "blind": 3.4, "indeed": 3.8}'::jsonb,
    mission_statement = 'To accelerate the worlds transition to sustainable energy and transport',
    
    common_roles = ARRAY['Software Engineer', 'Mechanical Engineer', 'Manufacturing Engineer', 'Data Scientist', 'Firmware Engineer', 'Battery Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 120000, "max": 200000, "currency": "USD"},
        "Senior Manufacturing Engineer": {"min": 130000, "max": 190000, "currency": "USD"},
        "Staff Engineer": {"min": 180000, "max": 280000, "currency": "USD"}
    }'::jsonb,
    career_growth = 'rapid',
    learning_development = 'Internal training programs, cross-functional exposure, cutting-edge technology projects, innovation challenges',
    
    esg_score = 9.2,
    diversity_inclusion = '{
        "women_in_engineering": "22%", 
        "sustainability_focus": "core_mission",
        "programs": ["diversity hiring initiatives", "STEM education support", "environmental impact"]
    }'::jsonb,
    impact_summary = 'Leading the transition to sustainable transportation and energy systems globally',
    
    hiring_process = ARRAY['Phone screening', 'Technical assessment', 'Panel interview', 'Practical problem solving', 'Final interview with hiring manager'],
    interview_experience_rating = 3.9,
    
    perks = ARRAY['Employee vehicle discount', 'Stock options', 'Free EV charging', 'On-site gym', 'Free snacks', 'Health clinic'],
    
    tech_stack = ARRAY['Python', 'C++', 'JavaScript', 'TensorFlow', 'ROS', 'Linux', 'Git', 'Docker', 'Embedded Systems'],
    engineering_culture = ARRAY['Innovation-focused', 'Rapid iteration', 'Cross-functional teams', 'First principles thinking', 'High performance', 'Mission-driven'],
    
    faq_links = ARRAY['https://www.tesla.com/careers', 'https://www.tesla.com/about'],
    profile_fit_tags = ARRAY['Mission-driven', 'High-performance environment', 'Sustainability focused', 'Engineering excellence', 'Innovation-minded'],
    
    remote_policy = 'Primarily on-site with limited remote options',
    relocation_support = 'conditional',
    
    news_links = '[
        {"title": "Tesla reports record deliveries", "url": "https://ir.tesla.com", "date": "2024-01-05"},
        {"title": "Tesla opens new Gigafactory", "url": "https://tesla.com/news", "date": "2024-02-12"}
    ]'::jsonb
WHERE name = 'Tesla';

-- Monzo - Digital Bank (London, UK)
UPDATE companies 
SET 
    culture_keywords = ARRAY['transparent', 'user-focused', 'innovative', 'collaborative', 'mission-driven'],
    employee_benefits = '{
        "healthcare": true, 
        "mental_health_support": 1500, 
        "learning_budget": 2000, 
        "flexible_working": true,
        "parental_leave": "enhanced"
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 4.3, "blind": 4.1, "builtin": 4.4}'::jsonb,
    mission_statement = 'To make money work for everyone by building the best current account in the world',
    
    common_roles = ARRAY['Software Engineer', 'Backend Engineer', 'Product Manager', 'Data Scientist', 'Mobile Engineer', 'Platform Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 55000, "max": 85000, "currency": "GBP"},
        "Senior Software Engineer": {"min": 75000, "max": 105000, "currency": "GBP"},
        "Staff Engineer": {"min": 95000, "max": 130000, "currency": "GBP"}
    }'::jsonb,
    career_growth = 'structured',
    learning_development = 'Learning budget, internal tech talks, conference attendance, mentorship program, skill development time',
    
    esg_score = 8.1,
    diversity_inclusion = '{
        "women_in_engineering": "28%", 
        "pay_transparency": true,
        "programs": ["inclusive hiring", "diversity mentoring", "accessibility focus"]
    }'::jsonb,
    impact_summary = 'Making banking transparent and accessible, helping people manage money better',
    
    hiring_process = ARRAY['Initial screening', 'Technical challenge', 'Technical interview', 'Cultural fit interview', 'Team meet'],
    interview_experience_rating = 4.2,
    
    perks = ARRAY['Mental health support', 'Learning budget', 'Flexible working', 'Free lunch', 'Team retreats', 'Wellbeing allowance'],
    
    tech_stack = ARRAY['Go', 'React', 'Kubernetes', 'AWS', 'PostgreSQL', 'Cassandra', 'Kafka', 'Docker'],
    engineering_culture = ARRAY['Microservices', 'Continuous deployment', 'Test-driven development', 'Transparency', 'Customer-focused'],
    
    faq_links = ARRAY['https://monzo.com/careers', 'https://monzo.com/blog/technology'],
    profile_fit_tags = ARRAY['Fintech passionate', 'User-focused', 'Startup mentality', 'Transparency advocates', 'Problem solvers'],
    
    remote_policy = 'Hybrid with flexible home/office balance',
    relocation_support = 'visa_sponsorship',
    
    news_links = '[
        {"title": "Monzo business banking expansion", "url": "https://monzo.com/blog", "date": "2024-02-01"},
        {"title": "New financial wellness features", "url": "https://monzo.com/news", "date": "2024-01-18"}
    ]'::jsonb
WHERE name = 'Monzo';

-- Revolut - Global Digital Bank (London, UK)
UPDATE companies 
SET 
    culture_keywords = ARRAY['fast-paced', 'global', 'innovative', 'data-driven', 'ambitious', 'results-focused'],
    employee_benefits = '{
        "healthcare": true, 
        "stock_options": true, 
        "learning_budget": 1500, 
        "travel_allowance": true,
        "relocation_support": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 3.9, "blind": 3.7, "builtin": 4.0}'::jsonb,
    mission_statement = 'To build a global financial super-app that unlocks the power of a borderless economy for everyone',
    
    common_roles = ARRAY['Software Engineer', 'Backend Engineer', 'Mobile Engineer', 'Data Scientist', 'Product Manager', 'DevOps Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 60000, "max": 90000, "currency": "GBP"},
        "Senior Software Engineer": {"min": 80000, "max": 120000, "currency": "GBP"},
        "Staff Engineer": {"min": 100000, "max": 140000, "currency": "GBP"}
    }'::jsonb,
    career_growth = 'rapid',
    learning_development = 'Internal training, tech conferences, cross-team mobility, leadership development, skill workshops',
    
    esg_score = 7.3,
    diversity_inclusion = '{
        "women_in_tech": "25%", 
        "international_team": "40+ countries",
        "programs": ["diversity hiring", "inclusion training", "global mobility"]
    }'::jsonb,
    impact_summary = 'Breaking down financial barriers and enabling global financial access for everyone',
    
    hiring_process = ARRAY['Recruiter screening', 'Technical assessment', 'Technical interview', 'System design', 'Culture fit interview'],
    interview_experience_rating = 3.8,
    
    perks = ARRAY['Stock options', 'Travel benefits', 'Learning budget', 'Flexible hours', 'Global mobility', 'Free Revolut premium'],
    
    tech_stack = ARRAY['Java', 'Kotlin', 'React', 'AWS', 'Kubernetes', 'PostgreSQL', 'Kafka', 'Redis'],
    engineering_culture = ARRAY['High performance', 'Continuous deployment', 'Microservices', 'Data-driven', 'Global scale', 'Innovation-focused'],
    
    faq_links = ARRAY['https://careers.revolut.com', 'https://revolut.com/news'],
    profile_fit_tags = ARRAY['High-growth environment', 'Global mindset', 'Fintech experience', 'Scale-focused', 'Results-driven'],
    
    remote_policy = 'Hybrid with international flexibility',
    relocation_support = 'yes',
    
    news_links = '[
        {"title": "Revolut expansion to new markets", "url": "https://revolut.com/news", "date": "2024-02-05"},
        {"title": "New cryptocurrency features", "url": "https://revolut.com/blog", "date": "2024-01-22"}
    ]'::jsonb
WHERE name = 'Revolut';

-- Northvolt - Battery Technology (Stockholm, Sweden)
UPDATE companies 
SET 
    culture_keywords = ARRAY['sustainability-driven', 'innovative', 'mission-focused', 'collaborative', 'green-tech', 'engineering-excellence'],
    employee_benefits = '{
        "healthcare": true, 
        "pension": true, 
        "learning_budget": 2500, 
        "sustainability_bonus": true,
        "relocation_support": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 4.1, "kununu": 4.0}'::jsonb,
    mission_statement = 'To build the greenest battery in the world and enable the European transition to renewable energy',
    
    common_roles = ARRAY['Battery Engineer', 'Materials Scientist', 'Process Engineer', 'Manufacturing Engineer', 'R&D Engineer', 'Quality Engineer'],
    salary_ranges = '{
        "Battery Engineer": {"min": 550000, "max": 750000, "currency": "SEK"},
        "Senior Materials Scientist": {"min": 600000, "max": 800000, "currency": "SEK"},
        "Manufacturing Engineer": {"min": 500000, "max": 700000, "currency": "SEK"}
    }'::jsonb,
    career_growth = 'structured',
    learning_development = 'Technical training programs, R&D collaborations, conference participation, cross-functional rotations',
    
    esg_score = 9.1,
    diversity_inclusion = '{
        "women_in_engineering": "30%", 
        "sustainability_commitment": "100% renewable energy",
        "programs": ["STEM outreach", "diversity hiring", "sustainability training"]
    }'::jsonb,
    impact_summary = 'Leading the European battery revolution with sustainable technology and circular economy principles',
    
    hiring_process = ARRAY['Technical screening', 'Technical assessment', 'Panel interview', 'Technical deep-dive', 'Culture and values fit'],
    interview_experience_rating = 4.0,
    
    perks = ARRAY['Sustainability bonus', 'Learning budget', 'Health benefits', 'Green commuting support', 'Innovation time', 'Conference attendance'],
    
    tech_stack = ARRAY['Materials Science', 'Manufacturing', 'Engineering', 'Process Control', 'Quality Systems', 'R&D Tools'],
    engineering_culture = ARRAY['Innovation-driven', 'Sustainability-first', 'Quality-focused', 'Cross-functional', 'Research-oriented', 'Continuous improvement'],
    
    faq_links = ARRAY['https://northvolt.com/careers', 'https://northvolt.com/sustainability'],
    profile_fit_tags = ARRAY['Sustainability passionate', 'Engineering excellence', 'Manufacturing expertise', 'Green-tech focused', 'Mission-driven'],
    
    remote_policy = 'Hybrid with on-site manufacturing requirements',
    relocation_support = 'yes',
    
    news_links = '[
        {"title": "Northvolt gigafactory expansion", "url": "https://northvolt.com/news", "date": "2024-02-03"},
        {"title": "Battery recycling breakthrough", "url": "https://northvolt.com/articles", "date": "2024-01-15"}
    ]'::jsonb
WHERE name = 'Northvolt';

-- DeepMind - AI Research (London, UK)
UPDATE companies 
SET 
    culture_keywords = ARRAY['research-driven', 'intellectually-curious', 'collaborative', 'cutting-edge', 'mission-focused', 'diverse'],
    employee_benefits = '{
        "healthcare": true, 
        "research_budget": 5000, 
        "conference_budget": 3000, 
        "sabbatical_program": true,
        "publication_support": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 4.5, "blind": 4.3}'::jsonb,
    mission_statement = 'To solve intelligence and use it to make the world a better place',
    
    common_roles = ARRAY['Research Scientist', 'Machine Learning Engineer', 'Software Engineer', 'Research Engineer', 'Applied Scientist', 'Data Scientist'],
    salary_ranges = '{
        "Research Scientist": {"min": 80000, "max": 150000, "currency": "GBP"},
        "Senior ML Engineer": {"min": 90000, "max": 140000, "currency": "GBP"},
        "Staff Research Scientist": {"min": 120000, "max": 200000, "currency": "GBP"}
    }'::jsonb,
    career_growth = 'lateral',
    learning_development = 'Research sabbaticals, top-tier conferences, publication support, internal seminars, collaboration with academia',
    
    esg_score = 8.7,
    diversity_inclusion = '{
        "women_in_research": "25%", 
        "phd_diversity": "global_representation",
        "programs": ["diversity in AI", "inclusive research", "academic partnerships"]
    }'::jsonb,
    impact_summary = 'Advancing artificial intelligence research to solve important problems and benefit humanity',
    
    hiring_process = ARRAY['Research portfolio review', 'Technical presentation', 'Research interview', 'Coding interview', 'Culture fit discussion'],
    interview_experience_rating = 4.4,
    
    perks = ARRAY['Research budget', 'Conference attendance', 'Publication support', 'Sabbatical program', 'Flexible research time', 'Academic collaborations'],
    
    tech_stack = ARRAY['Python', 'TensorFlow', 'Research', 'Mathematics', 'JAX', 'PyTorch', 'Distributed Systems', 'Cloud Computing'],
    engineering_culture = ARRAY['Research excellence', 'Open collaboration', 'Peer review', 'Scientific rigor', 'Innovation-focused', 'Publication-driven'],
    
    faq_links = ARRAY['https://deepmind.com/careers', 'https://deepmind.com/research'],
    profile_fit_tags = ARRAY['PhD preferred', 'Research background', 'AI/ML expertise', 'Academic mindset', 'Curiosity-driven'],
    
    remote_policy = 'Hybrid with flexible research arrangements',
    relocation_support = 'visa_sponsorship',
    
    news_links = '[
        {"title": "DeepMind breakthrough in protein folding", "url": "https://deepmind.com/blog", "date": "2024-02-10"},
        {"title": "New AI safety research initiative", "url": "https://deepmind.com/research", "date": "2024-01-28"}
    ]'::jsonb
WHERE name = 'DeepMind';

-- OpenAI - AI Research & Deployment (San Francisco, CA, USA)
UPDATE companies 
SET 
    culture_keywords = ARRAY['mission-driven', 'cutting-edge', 'collaborative', 'fast-paced', 'safety-focused', 'innovative'],
    employee_benefits = '{
        "healthcare": true, 
        "stock_options": true, 
        "learning_budget": 4000, 
        "mental_health": 2000,
        "unlimited_pto": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 4.2, "blind": 4.0, "levels_fyi": 4.1}'::jsonb,
    mission_statement = 'To ensure that artificial general intelligence benefits all of humanity',
    
    common_roles = ARRAY['Research Scientist', 'Machine Learning Engineer', 'Software Engineer', 'AI Safety Researcher', 'Applied AI Engineer', 'Research Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 180000, "max": 280000, "currency": "USD"},
        "Research Scientist": {"min": 200000, "max": 350000, "currency": "USD"},
        "Senior ML Engineer": {"min": 220000, "max": 320000, "currency": "USD"}
    }'::jsonb,
    career_growth = 'rapid',
    learning_development = 'Cutting-edge research, top conferences, internal seminars, cross-team collaboration, publication opportunities',
    
    esg_score = 8.9,
    diversity_inclusion = '{
        "women_in_research": "22%", 
        "ai_safety_focus": "core_mission",
        "programs": ["AI safety research", "responsible AI development", "diversity in AI"]
    }'::jsonb,
    impact_summary = 'Developing safe and beneficial artificial general intelligence for the benefit of all humanity',
    
    hiring_process = ARRAY['Resume review', 'Technical phone screen', 'Technical deep-dive', 'Research presentation', 'Culture and mission alignment'],
    interview_experience_rating = 4.1,
    
    perks = ARRAY['Stock options', 'Unlimited PTO', 'Learning budget', 'Mental health support', 'Cutting-edge research', 'Conference attendance'],
    
    tech_stack = ARRAY['Python', 'PyTorch', 'Distributed Systems', 'Research', 'TensorFlow', 'Kubernetes', 'Cloud Computing', 'GPUs'],
    engineering_culture = ARRAY['Research excellence', 'Safety-first', 'Rapid iteration', 'Open collaboration', 'Mission-focused', 'Innovation-driven'],
    
    faq_links = ARRAY['https://openai.com/careers', 'https://openai.com/research'],
    profile_fit_tags = ARRAY['AI/ML expertise', 'Research background', 'Safety-conscious', 'Mission alignment', 'Cutting-edge focus'],
    
    remote_policy = 'Hybrid with flexible arrangements for research',
    relocation_support = 'visa_sponsorship',
    
    news_links = '[
        {"title": "OpenAI launches new GPT model", "url": "https://openai.com/blog", "date": "2024-02-15"},
        {"title": "AI safety research updates", "url": "https://openai.com/research", "date": "2024-01-30"}
    ]'::jsonb
WHERE name = 'OpenAI';

-- Gaana - Music Streaming (Rotterdam)
UPDATE companies 
SET 
    culture_keywords = ARRAY['music-focused', 'regional-expertise', 'user-centric', 'innovative', 'diverse'],
    employee_benefits = '{
        "healthcare": true, 
        "music_subscriptions": "free", 
        "learning_budget": 1500, 
        "flexible_working": true
    }'::jsonb,
    work_env_type = 'hybrid',
    review_scores = '{"glassdoor": 3.8, "indeed": 3.9}'::jsonb,
    mission_statement = 'To bring the joy of music to millions of users through innovative streaming technology',
    
    common_roles = ARRAY['Software Engineer', 'Backend Engineer', 'Mobile Engineer', 'Data Scientist', 'Product Manager', 'DevOps Engineer'],
    salary_ranges = '{
        "Software Engineer": {"min": 50000, "max": 80000, "currency": "EUR"},
        "Senior Software Engineer": {"min": 70000, "max": 100000, "currency": "EUR"},
        "Data Scientist": {"min": 60000, "max": 90000, "currency": "EUR"}
    }'::jsonb,
    career_growth = 'structured',
    learning_development = 'Tech conferences, internal workshops, cross-team collaboration, music industry insights',
    
    esg_score = 7.2,
    diversity_inclusion = '{
        "cultural_diversity": "multicultural_team", 
        "music_genre_diversity": "inclusive_content",
        "programs": ["inclusive hiring", "cultural awareness"]
    }'::jsonb,
    impact_summary = 'Democratizing access to music and supporting artists through digital streaming platform',
    
    hiring_process = ARRAY['Initial screening', 'Technical assessment', 'Technical interview', 'Product discussion', 'Team fit'],
    interview_experience_rating = 3.7,
    
    perks = ARRAY['Free music subscriptions', 'Flexible working', 'Learning budget', 'Team music events', 'Concert tickets'],
    
    tech_stack = ARRAY['Python', 'Java', 'React', 'Data Science', 'AWS', 'Kubernetes', 'Apache Kafka', 'Redis'],
    engineering_culture = ARRAY['User-focused', 'Data-driven', 'Agile development', 'Music-passionate', 'Continuous improvement'],
    
    faq_links = ARRAY['https://gaana.com/careers', 'https://gaana.com/about'],
    profile_fit_tags = ARRAY['Music enthusiasts', 'Streaming technology', 'User experience focused', 'Regional market understanding'],
    
    remote_policy = 'Hybrid with flexible work arrangements',
    relocation_support = 'conditional',
    
    news_links = '[
        {"title": "Gaana launches regional music features", "url": "https://gaana.com/news", "date": "2024-01-25"},
        {"title": "New artist discovery platform", "url": "https://gaana.com/blog", "date": "2024-01-12"}
    ]'::jsonb
WHERE name = 'Gaana';

-- ============================================
-- VERIFICATION QUERIES
-- ============================================

-- Check that all your companies were updated
SELECT 
    name,
    CASE WHEN culture_keywords IS NOT NULL THEN '✅' ELSE '❌' END as has_culture,
    CASE WHEN work_env_type IS NOT NULL THEN '✅' ELSE '❌' END as has_work_env,
    CASE WHEN common_roles IS NOT NULL THEN '✅' ELSE '❌' END as has_roles,
    CASE WHEN esg_score IS NOT NULL THEN '✅' ELSE '❌' END as has_esg
FROM companies 
ORDER BY name;

-- Check data completeness using our function
SELECT 
    name,
    ROUND(calculate_company_completeness(id), 2) as completeness_score
FROM companies
ORDER BY completeness_score DESC;

-- View overall enhancement status
SELECT * FROM company_enhancement_status;
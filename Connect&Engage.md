╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 Connect & Engage: Cached, Intent-Aware Contact Suggestions                                                                        
                                                                                                                                   
 Feature: Column 2 in Saved Companies Kanban - On-Demand Contact Discovery                                                         
 Status: Planning                                                                                                                  
                                                                                                                                   
 ---                                                                                                                               
 Vision                                                                                                                            
                                                                                                                                   
 Build cached, intent-aware contact suggestions (on-demand, not pre-computed). When user opens Column 2 for a company:             
                                                                                                                                   
 1. Fetch contacts using deterministic logic based on Tier + Company Stage                                                         
 2. Cache in company_contacts table (30-day TTL)                                                                                   
 3. Surface 3-6 relevant contacts with LinkedIn-first approach (no email in MVP)                                                   
                                                                                                                                   
 NOT a generic LinkedIn search (that's Clay/Sales Nav). The system infers WHO to contact based on context.                         
                                                                                                                                   
 ---                                                                                                                               
 Contact Type Inference Logic                                                                                                      
                                                                                                                                   
 Two Axes: Tier + Company Stage                                                                                                    
 ┌──────┬──────────────────────────────┬─────────────────────────┬────────────────────────────────────────────┐                    
 │ Tier │        Company Stage         │     Inferred Intent     │             Contacts (3-6 max)             │                    
 ├──────┼──────────────────────────────┼─────────────────────────┼────────────────────────────────────────────┤                    
 │ A    │ Any                          │ Active application      │ 2x Internal Recruiter + 1x Hiring Manager  │                    
 ├──────┼──────────────────────────────┼─────────────────────────┼────────────────────────────────────────────┤                    
 │ B    │ Any                          │ Speculative application │ 1x Internal Recruiter + 1x Peer Contact    │                    
 ├──────┼──────────────────────────────┼─────────────────────────┼────────────────────────────────────────────┤                    
 │ C    │ Startup (<200 employees)     │ Speculative outreach    │ 1x Founder/C-Suite + 1x External Recruiter │                    
 ├──────┼──────────────────────────────┼─────────────────────────┼────────────────────────────────────────────┤                    
 │ C    │ Established (200+ employees) │ Speculative outreach    │ 1x Dept Head + 1x External Recruiter       │                    
 └──────┴──────────────────────────────┴─────────────────────────┴────────────────────────────────────────────┘                    
 Company Stage Heuristic                                                                                                           
                                                                                                                                   
 def is_startup(company: dict) -> bool:                                                                                            
     """Determine if company is startup (founder-reachable)."""                                                                    
     employee_count = company.get("employee_count") or company.get("size")                                                         
     company_type = company.get("company_type", "").lower()                                                                        
                                                                                                                                   
     # Explicit startup signals                                                                                                    
     if company_type in ("startup", "seed", "series_a", "series_b"):                                                               
         return True                                                                                                               
                                                                                                                                   
     # Size-based heuristic                                                                                                        
     if isinstance(employee_count, int) and employee_count < 200:                                                                  
         return True                                                                                                               
     if isinstance(employee_count, str):                                                                                           
         # Handle ranges like "51-200", "1-50"                                                                                     
         if any(x in employee_count.lower() for x in ["1-", "11-", "51-", "small"]):                                               
             return True                                                                                                           
                                                                                                                                   
     return False                                                                                                                  
                                                                                                                                   
 Contact Role Definitions                                                                                                          
 ┌────────────────────┬─────────────────────────┬──────────────────────────────────────────────────────┐                           
 │    Contact Type    │       Description       │                Apollo Search Strategy                │                           
 ├────────────────────┼─────────────────────────┼──────────────────────────────────────────────────────┤                           
 │ Internal Recruiter │ TA/Recruiter at company │ title: "Recruiter" OR "Talent Acquisition" + company │                           
 ├────────────────────┼─────────────────────────┼──────────────────────────────────────────────────────┤                           
 │ Hiring Manager     │ Manager of target dept  │ title: job department + seniority "Manager/Director" │                           
 ├────────────────────┼─────────────────────────┼──────────────────────────────────────────────────────┤                           
 │ Peer Contact       │ Someone in similar role │ title: similar to user's target_role + company       │                           
 ├────────────────────┼─────────────────────────┼──────────────────────────────────────────────────────┤                           
 │ Dept Head          │ Department leader       │ title: "Head of" OR "Director" + relevant dept       │                           
 ├────────────────────┼─────────────────────────┼──────────────────────────────────────────────────────┤                           
 │ Founder/C-Suite    │ Decision maker          │ title: "CEO/CTO/Founder/Co-Founder" + company        │                           
 ├────────────────────┼─────────────────────────┼──────────────────────────────────────────────────────┤                           
 │ External Recruiter │ Agency recruiter        │ title: "Recruiter" + industry (no company filter)    │                           
 └────────────────────┴─────────────────────────┴──────────────────────────────────────────────────────┘                           
 ---                                                                                                                               
 Data Model                                                                                                                        
                                                                                                                                   
 New Table: company_contacts                                                                                                       
                                                                                                                                   
 CREATE TABLE company_contacts (                                                                                                   
     id UUID PRIMARY KEY DEFAULT gen_random_uuid(),                                                                                
                                                                                                                                   
     -- Foreign Keys                                                                                                               
     company_id UUID REFERENCES companies(id),       -- Nullable for LLM-generated companies                                       
     company_name TEXT NOT NULL,                     -- Always populated (denormalized)                                            
                                                                                                                                   
     -- Contact Info                                                                                                               
     first_name TEXT NOT NULL,                                                                                                     
     last_name TEXT NOT NULL,                                                                                                      
     full_name TEXT GENERATED ALWAYS AS (first_name || ' ' || last_name) STORED,                                                   
     linkedin_url TEXT,                              -- Primary contact method in MVP                                              
     headline TEXT,                                  -- LinkedIn headline                                                          
     current_title TEXT,                                                                                                           
     current_department TEXT,                        -- 'Engineering', 'Talent Acquisition', etc.                                  
     seniority TEXT,                                 -- 'IC', 'Manager', 'Director', 'VP', 'C-Suite'                               
                                                                                                                                   
     -- Contact Classification                                                                                                     
     contact_type TEXT NOT NULL,                     -- 'internal_recruiter', 'hiring_manager', 'peer', 'dept_head', 'founder',    
 'external_recruiter'                                                                                                              
     relevance_tier TEXT,                            -- 'A', 'B', 'C' - which tier triggered this                                  
     relevance_reason TEXT,                          -- "Recruits for Engineering", "Manages QA team"                              
                                                                                                                                   
     -- Job Context (optional)                                                                                                     
     related_job_id UUID REFERENCES jobs(id),                                                                                      
     related_job_title TEXT,                                                                                                       
                                                                                                                                   
     -- Source Tracking (enables Phase 1 without Apollo)                                                                           
     source_provider TEXT NOT NULL DEFAULT 'manual', -- 'apollo', 'manual', 'linkedin_search_link'                                 
     apollo_person_id TEXT,                          -- Apollo's unique ID (if from Apollo)                                        
     apollo_fetched_at TIMESTAMPTZ,                                                                                                
     apollo_raw_response JSONB,                                                                                                    
                                                                                                                                   
     -- Email (Phase 2 - not exposed in MVP)                                                                                       
     email TEXT,                                                                                                                   
     email_status TEXT,                              -- 'verified', 'guessed', 'unavailable'                                       
                                                                                                                                   
     -- Lifecycle                                                                                                                  
     created_at TIMESTAMPTZ DEFAULT NOW(),                                                                                         
     updated_at TIMESTAMPTZ DEFAULT NOW(),                                                                                         
     expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '30 days'),  -- 30-day TTL                                                   
                                                                                                                                   
     -- Constraints                                                                                                                
     UNIQUE(company_name, linkedin_url)              -- Prevent duplicates per company                                             
 );                                                                                                                                
                                                                                                                                   
 -- Indexes                                                                                                                        
 CREATE INDEX idx_company_contacts_company ON company_contacts(company_name);                                                      
 CREATE INDEX idx_company_contacts_type ON company_contacts(contact_type);                                                         
 CREATE INDEX idx_company_contacts_expires ON company_contacts(expires_at);                                                        
                                                                                                                                   
 Key Design Decisions                                                                                                              
 ┌────────────────────────────┬─────────────────────────────────────────────────────────────────┐                                  
 │          Decision          │                            Rationale                            │                                  
 ├────────────────────────────┼─────────────────────────────────────────────────────────────────┤                                  
 │ company_id nullable        │ LLM-generated Tier C companies have no DB ID                    │                                  
 ├────────────────────────────┼─────────────────────────────────────────────────────────────────┤                                  
 │ source_provider field      │ Ship Phase 1 with manual/linkedin_search_link, add Apollo later │                                  
 ├────────────────────────────┼─────────────────────────────────────────────────────────────────┤                                  
 │ expires_at column          │ 30-day TTL for cache invalidation                               │                                  
 ├────────────────────────────┼─────────────────────────────────────────────────────────────────┤                                  
 │ email exists but hidden    │ Backend stores it, frontend doesn't show in MVP                 │                                  
 ├────────────────────────────┼─────────────────────────────────────────────────────────────────┤                                  
 │ LinkedIn URL as unique key │ Prevents duplicates, works without Apollo ID                    │                                  
 └────────────────────────────┴─────────────────────────────────────────────────────────────────┘                                  
 ---                                                                                                                               
 MVP Scope (Phase 1)                                                                                                               
                                                                                                                                   
 What Ships                                                                                                                        
                                                                                                                                   
 1. On-demand contact fetch when user opens Column 2                                                                               
 2. Cache with 30-day TTL in company_contacts table                                                                                
 3. 3-6 contacts per company based on Tier + Company Stage                                                                         
 4. LinkedIn-first UX:                                                                                                             
   - Name + Title + Headline                                                                                                       
   - "Open LinkedIn" button                                                                                                        
   - "Copy LinkedIn Search" fallback (if no direct URL)                                                                            
 5. No email reveal (stored but not exposed)                                                                                       
                                                                                                                                   
 What Doesn't Ship (Phase 2+)                                                                                                      
                                                                                                                                   
 - Email reveal with Apollo credits                                                                                                
 - User interaction tracking (user_contact_interactions table)                                                                     
 - Pre-computed contacts on company save                                                                                           
 - Contact refresh/staleness indicators                                                                                            
                                                                                                                                   
 ---                                                                                                                               
 API Design                                                                                                                        
                                                                                                                                   
 Get Contacts for Company                                                                                                          
                                                                                                                                   
 GET /api/companies/{company_name}/contacts?tier=A                                                                                 
                                                                                                                                   
 Response:                                                                                                                         
 {                                                                                                                                 
   "company_name": "OpenAI",                                                                                                       
   "contacts": [                                                                                                                   
     {                                                                                                                             
       "id": "uuid",                                                                                                               
       "full_name": "Sarah Chen",                                                                                                  
       "current_title": "Technical Recruiter - AI Research",                                                                       
       "headline": "Helping AI researchers find their next role",                                                                  
       "linkedin_url": "https://linkedin.com/in/sarahchen",                                                                        
       "contact_type": "internal_recruiter",                                                                                       
       "relevance_reason": "Recruits for AI Research team"                                                                         
     },                                                                                                                            
     {                                                                                                                             
       "id": "uuid",                                                                                                               
       "full_name": "David Kim",                                                                                                   
       "current_title": "Engineering Manager - ML Infrastructure",                                                                 
       "headline": "Building the future of AI @ OpenAI",                                                                           
       "linkedin_url": "https://linkedin.com/in/davidkim",                                                                         
       "contact_type": "hiring_manager",                                                                                           
       "relevance_reason": "Manages ML Infrastructure team"                                                                        
     }                                                                                                                             
   ],                                                                                                                              
   "source": "cache",           // or "fresh" if just fetched                                                                      
   "cached_at": "2026-01-15T10:00:00Z",                                                                                            
   "expires_at": "2026-02-14T10:00:00Z"                                                                                            
 }                                                                                                                                 
                                                                                                                                   
 LinkedIn Search Fallback                                                                                                          
                                                                                                                                   
 When no direct contacts available:                                                                                                
 GET /api/companies/{company_name}/contacts?tier=C                                                                                 
                                                                                                                                   
 Response:                                                                                                                         
 {                                                                                                                                 
   "company_name": "Stealth AI Startup",                                                                                           
   "contacts": [],                                                                                                                 
   "linkedin_search_url":                                                                                                          
 "https://www.linkedin.com/search/results/people/?keywords=founder%20stealth%20ai&origin=GLOBAL_SEARCH_HEADER",                    
   "fallback_reason": "No cached contacts for LLM-generated company"                                                               
 }                                                                                                                                 
                                                                                                                                   
 ---                                                                                                                               
 Implementation Steps                                                                                                              
                                                                                                                                   
 Step 1: Database Migration                                                                                                        
                                                                                                                                   
 Create company_contacts table in Supabase.                                                                                        
                                                                                                                                   
 Step 2: Contact Inference Service                                                                                                 
                                                                                                                                   
 # backend/services/contacts/contact_inference.py                                                                                  
                                                                                                                                   
 class ContactInferenceService:                                                                                                    
     """Determines which contact types to fetch based on tier + company stage."""                                                  
                                                                                                                                   
     def get_contact_types(                                                                                                        
         self,                                                                                                                     
         tier: Literal["A", "B", "C"],                                                                                             
         company: dict,                                                                                                            
     ) -> List[ContactTypeSpec]:                                                                                                   
         """                                                                                                                       
         Returns list of contact types to fetch with counts.                                                                       
                                                                                                                                   
         Tier A: 2 recruiters + 1 hiring manager                                                                                   
         Tier B: 1 recruiter + 1 peer                                                                                              
         Tier C (startup): 1 founder + 1 external recruiter                                                                        
         Tier C (established): 1 dept head + 1 external recruiter                                                                  
         """                                                                                                                       
         is_startup = self._is_startup(company)                                                                                    
                                                                                                                                   
         if tier == "A":                                                                                                           
             return [                                                                                                              
                 ContactTypeSpec("internal_recruiter", count=2),                                                                   
                 ContactTypeSpec("hiring_manager", count=1),                                                                       
             ]                                                                                                                     
         elif tier == "B":                                                                                                         
             return [                                                                                                              
                 ContactTypeSpec("internal_recruiter", count=1),                                                                   
                 ContactTypeSpec("peer", count=1),                                                                                 
             ]                                                                                                                     
         else:  # Tier C                                                                                                           
             if is_startup:                                                                                                        
                 return [                                                                                                          
                     ContactTypeSpec("founder", count=1),                                                                          
                     ContactTypeSpec("external_recruiter", count=1),                                                               
                 ]                                                                                                                 
             else:                                                                                                                 
                 return [                                                                                                          
                     ContactTypeSpec("dept_head", count=1),                                                                        
                     ContactTypeSpec("external_recruiter", count=1),                                                               
                 ]                                                                                                                 
                                                                                                                                   
 Step 3: Contact Routes                                                                                                            
                                                                                                                                   
 # backend/routes/contacts_routes.py                                                                                               
                                                                                                                                   
 @router.get("/api/companies/{company_name}/contacts")                                                                             
 async def get_company_contacts(                                                                                                   
     company_name: str,                                                                                                            
     tier: str = Query(...),                                                                                                       
     job_id: Optional[str] = None,                                                                                                 
 ):                                                                                                                                
     """                                                                                                                           
     Get cached contacts for a company, or fetch fresh if expired/missing.                                                         
     """                                                                                                                           
     pass                                                                                                                          
                                                                                                                                   
 Step 4: Frontend - Contact Card                                                                                                   
                                                                                                                                   
 // frontend/components/contacts/ContactCard.tsx                                                                                   
                                                                                                                                   
 interface ContactCardProps {                                                                                                      
   contact: {                                                                                                                      
     full_name: string;                                                                                                            
     current_title: string;                                                                                                        
     headline?: string;                                                                                                            
     linkedin_url?: string;                                                                                                        
     contact_type: string;                                                                                                         
     relevance_reason: string;                                                                                                     
   };                                                                                                                              
 }                                                                                                                                 
                                                                                                                                   
 // Display:                                                                                                                       
 // - Initials avatar                                                                                                              
 // - Name + Title                                                                                                                 
 // - Relevance badge ("Recruiter", "Hiring Manager", "Founder")                                                                   
 // - [Open LinkedIn] button                                                                                                       
 // - [Copy Search] fallback if no URL                                                                                             
                                                                                                                                   
 Step 5: Frontend - Integrate into KanbanNetworkingPanel                                                                           
                                                                                                                                   
 Add "Suggested Contacts" section above existing networking guidance.                                                              
                                                                                                                                   
 ---                                                                                                                               
 Files to Create/Modify                                                                                                            
                                                                                                                                   
 New Files                                                                                                                         
 ┌────────────────────────────────────────────────────┬──────────────────────────────┐                                             
 │                        File                        │           Purpose            │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ backend/services/contacts/__init__.py              │ Package init                 │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ backend/services/contacts/contact_inference.py     │ Tier → contact type logic    │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ backend/services/contacts/contact_service.py       │ CRUD operations for contacts │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ backend/routes/contacts_routes.py                  │ Contact API endpoints        │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ frontend/components/contacts/ContactCard.tsx       │ Contact display card         │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ frontend/components/contacts/SuggestedContacts.tsx │ Contact list wrapper         │                                             
 ├────────────────────────────────────────────────────┼──────────────────────────────┤                                             
 │ frontend/types/contacts.ts                         │ TypeScript types             │                                             
 └────────────────────────────────────────────────────┴──────────────────────────────┘                                             
 Modified Files                                                                                                                    
 ┌─────────────────────────────────────────────────────────┬───────────────────────────────┐                                       
 │                          File                           │            Change             │                                       
 ├─────────────────────────────────────────────────────────┼───────────────────────────────┤                                       
 │ backend/main.py                                         │ Register contacts router      │                                       
 ├─────────────────────────────────────────────────────────┼───────────────────────────────┤                                       
 │ frontend/components/dashboard/KanbanNetworkingPanel.tsx │ Add SuggestedContacts section │                                       
 └─────────────────────────────────────────────────────────┴───────────────────────────────┘                                       
 Database Migration                                                                                                                
                                                                                                                                   
 -- migrations/20260119_create_company_contacts.sql                                                                                
 -- (Full SQL from Data Model section above)                                                                                       
                                                                                                                                   
 ---                                                                                                                               
 Testing Plan                                                                                                                      
                                                                                                                                   
 Unit Tests                                                                                                                        
                                                                                                                                   
 1. test_contact_inference.py - Verify tier + stage → contact types                                                                
 2. test_is_startup.py - Test company stage heuristic                                                                              
                                                                                                                                   
 Integration Tests                                                                                                                 
                                                                                                                                   
 1. test_contacts_api.py - Test GET /contacts endpoint                                                                             
 2. test_contact_caching.py - Verify 30-day TTL behavior                                                                           
                                                                                                                                   
 Manual E2E Test                                                                                                                   
                                                                                                                                   
 1. Save a Tier A company (e.g., Stripe)                                                                                           
 2. Open Column 2 → See 2 recruiters + 1 hiring manager                                                                            
 3. Click "Open LinkedIn" → Opens profile in new tab                                                                               
 4. Save a Tier C startup → See 1 founder + 1 external recruiter                                                                   
 5. Save a Tier C enterprise → See 1 dept head + 1 external recruiter                                                              
                                                                                                                                   
 ---                                                                                                                               
 Phase 2 Preview (Post-MVP)                                                                                                        
 ┌────────────────────────┬─────────────────────────────────────────────────────┐                                                  
 │        Feature         │                     Description                     │                                                  
 ├────────────────────────┼─────────────────────────────────────────────────────┤                                                  
 │ Apollo Integration     │ Auto-fetch contacts via Apollo API                  │                                                  
 ├────────────────────────┼─────────────────────────────────────────────────────┤                                                  
 │ Email Reveal           │ Show verified emails (costs credits)                │                                                  
 ├────────────────────────┼─────────────────────────────────────────────────────┤                                                  
 │ Interaction Tracking   │ Track: suggested → viewed → reached_out → connected │                                                  
 ├────────────────────────┼─────────────────────────────────────────────────────┤                                                  
 │ Pre-compute for Tier A │ Background fetch when company saved                 │                                                  
 └────────────────────────┴─────────────────────────────────────────────────────┘                                                  
 ---                                                                                                                               
 Environment Variables                                                                                                             
                                                                                                                                   
 # Phase 1 (MVP) - None required                                                                                                   
                                                                                                                                   
 # Phase 2 (Apollo)                                                                                                                
 APOLLO_API_KEY=your_apollo_api_key                                                                                                
 APOLLO_CREDITS_WARNING_THRESHOLD=50                                                                                               
                                                                                                                                   
 ---                                                                                                                               
 Risk Assessment                                                                                                                   
 ┌───────────────────────────┬──────────────────────────────────────────────┐                                                      
 │           Risk            │                  Mitigation                  │                                                      
 ├───────────────────────────┼──────────────────────────────────────────────┤                                                      
 │ Empty contacts in Phase 1 │ LinkedIn search fallback always works        │                                                      
 ├───────────────────────────┼──────────────────────────────────────────────┤                                                      
 │ Stale contacts            │ 30-day TTL, manual refresh option            │                                                      
 ├───────────────────────────┼──────────────────────────────────────────────┤                                                      
 │ No Apollo in MVP          │ Ship with manual seed data + search fallback │                                                      
 └───────────────────────────┴──────────────────────────────────────────────┘                                                      
 ---                                                                                                                               
 Success Metrics                                                                                                                   
                                                                                                                                   
 1. Contacts viewed: % of Column 2 opens that show contacts                                                                        
 2. LinkedIn clicks: % of contacts where user clicks LinkedIn                                                                      
 3. Search fallback usage: Track when fallback is needed (improvement signal)                                                      
                                                                                                                                   
 ---                                                                                                                               
 Created: 2026-01-19                                                                                                               
 Feature: Connect & Engage - Cached, Intent-Aware Contacts 



  ---                                                                                                                              
  One Minor Gap (Edge Case)                                                                                                        
                                                                                                                                   
  If apollo_person_id IS NULL AND company_id IS NULL (LLM company + manual entry without Apollo), there's no unique constraint     
  covering this case. However:                                                                                                     
  - Apollo client skips contacts with empty IDs (apollo_client.py:241-243)                                                         
  - This scenario only occurs with manual store_contacts calls for LLM companies                                                   
  - Low risk in practice, but could add a 4th index if needed     
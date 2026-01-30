 Ingestion Alignment TODO List                                                                                                     
                                                                                                                                   
 Goal: Ensure company-enrichment-tool → Supabase → backend code are aligned.                                                       
 Constraint: No logic changes. Only fix mappings, names, and add defensive documentation.                                          
                                                                                                                                   
 ---                                                                                                                               
 DECISION 1: Job Language ✅ INGEST IT                                                                                             
                                                                                                                                   
 Decision: Add language field to CanonicalJob and jobs table.                                                                      
                                                                                                                                   
 ---                                                                                                                               
 DECISION 2: Job Description ✅ INGEST IT                                                                                          
                                                                                                                                   
 Decision: Add description field to CanonicalJob and jobs table.                                                                   
 - Keep required_skills mapping but document strongly as Keywords tags                                                             
 - Add verification: % non-null description after ingest (expect ~99%)                                                             
 - Add invariant: description is persisted but NOT used in tiering/scoring yet                                                     
                                                                                                                                   
 ---                                                                                                                               
 TODO: Ingestion Fixes (company-enrichment-tool)                                                                                   
                                                                                                                                   
 File: src/models/canonical_job.py                                                                                                 
 Task: Add WARNING comment on required_skills                                                                                      
 Change: Add: # WARNING: Populated from PredictLeads Keywords (tags), NOT parsed job skills. Do not treat as skill ontology.       
 Status: [ ]                                                                                                                       
 ────────────────────────────────────────                                                                                          
 Task: Add language field                                                                                                          
 Change: Add: language: Optional[str] = None                                                                                       
 Status: [ ]                                                                                                                       
 ────────────────────────────────────────                                                                                          
 Task: Add description field                                                                                                       
 Change: Add: description: Optional[str] = None # Raw job description for future skills extraction                                 
 Status: [ ]                                                                                                                       
 File: src/providers/predictleads_xlsx/job_mapper.py                                                                               
 Task: Strengthen _extract_skills docstring                                                                                        
 Line: 276                                                                                                                         
 Change: """WARNING: This extracts PredictLeads Keywords (tags), NOT parsed job skills. Do not treat as skill ontology."""         
 Status: [ ]                                                                                                                       
 ────────────────────────────────────────                                                                                          
 Task: Add language extraction                                                                                                     
 Line: map_row()                                                                                                                   
 Change: language = self._clean_str(row.get("Job Language"))                                                                       
 Status: [ ]                                                                                                                       
 ────────────────────────────────────────                                                                                          
 Task: Add description extraction                                                                                                  
 Line: map_row()                                                                                                                   
 Change: description = self._clean_str(row.get("Description"))                                                                     
 Status: [ ]                                                                                                                       
 ────────────────────────────────────────                                                                                          
 Task: Pass language to CanonicalJob                                                                                               
 Line: return statement                                                                                                            
 Change: Add language=language                                                                                                     
 Status: [ ]                                                                                                                       
 ────────────────────────────────────────                                                                                          
 Task: Pass description to CanonicalJob                                                                                            
 Line: return statement                                                                                                            
 Change: Add description=description                                                                                               
 Status: [ ]                                                                                                                       
 File: src/providers/predictleads_xlsx/ingestion.py                                                                                
 Task: Document skipped sheets                                                                                                     
 Change: Add comment: # NOTE: Technology Detections, News Events, Financing Events sheets intentionally not read. Future           
 enrichment                                                                                                                        
    via crawl4ai.                                                                                                                  
 Status: [ ]                                                                                                                       
 ---                                                                                                                               
 TODO: Backend Code Alignment (career-advisor-bot)                                                                                 
                                                                                                                                   
 File: services/tiering/company_tiering_service.py                                                                                 
 ┌───────────────────────────┬───────────────────┬──────────────────────────────────────────────────────────────────────┬────────┐ 
 │           Task            │     Location      │                                Change                                │ Status │ 
 ├───────────────────────────┼───────────────────┼──────────────────────────────────────────────────────────────────────┼────────┤ 
 │ Add defensive assertion   │ Near filtering    │ Add: # INVARIANT: If job.language is missing,                        │        │ 
 │ for language fallback     │ section (~line    │ company.working_language is the only supported source. Do not assume │ [ ]    │ 
 │                           │ 667)              │  partial job-level language support.                                 │        │ 
 ├───────────────────────────┼───────────────────┼──────────────────────────────────────────────────────────────────────┼────────┤ 
 │ Document required_skills  │ Near skills usage │ Add: # WARNING: required_skills contains PredictLeads Keywords       │ [ ]    │ 
 │ limitation                │                   │ (tags), not ontology-mapped skills.                                  │        │ 
 └───────────────────────────┴───────────────────┴──────────────────────────────────────────────────────────────────────┴────────┘ 
 File: services/filtering/fact_filter_service.py                                                                                   
 Task: Document language source                                                                                                    
 Location: In _convert_user or filter method                                                                                       
 Change: Add: # Language filtering uses user.working_language_pref matched against company.working_language (job-level language    
 not                                                                                                                               
    available)                                                                                                                     
 Status: [ ]                                                                                                                       
 File: backend/INVARIANTS.md                                                                                                       
 ┌───────────────────────────┬───────────────┬──────────────────────────────────────────────────────────────────────────┬────────┐ 
 │           Task            │    Section    │                                  Change                                  │ Status │ 
 ├───────────────────────────┼───────────────┼──────────────────────────────────────────────────────────────────────────┼────────┤ 
 │ Document required_skills  │ Section 7     │ Add: jobs.required_skills contains PredictLeads Keywords tags, not       │        │ 
 │ = Keywords                │ (Known        │ parsed skills from job descriptions                                      │ [ ]    │ 
 │                           │ Issues)       │                                                                          │        │ 
 ├───────────────────────────┼───────────────┼──────────────────────────────────────────────────────────────────────────┼────────┤ 
 │ Document job language now │ Section 7     │ Add: jobs.language now ingested from PredictLeads. Filtering can use     │        │ 
 │  available                │ (Known        │ job-level language when available, with company.working_language as      │ [ ]    │ 
 │                           │ Issues)       │ fallback.                                                                │        │ 
 ├───────────────────────────┼───────────────┼──────────────────────────────────────────────────────────────────────────┼────────┤ 
 │ Document description      │ Section 7     │ Add: jobs.description is persisted for future skills extraction but NOT  │        │ 
 │ persisted but unused      │ (Known        │ used in tiering/scoring.                                                 │ [ ]    │ 
 │                           │ Issues)       │                                                                          │        │ 
 └───────────────────────────┴───────────────┴──────────────────────────────────────────────────────────────────────────┴────────┘ 
 ---                                                                                                                               
 TODO: Supabase Migration                                                                                                          
                                                                                                                                   
 New columns to add to jobs table:                                                                                                 
                                                                                                                                   
 -- Migration: Add language and description columns to jobs table                                                                  
 ALTER TABLE jobs ADD COLUMN IF NOT EXISTS language TEXT;                                                                          
 ALTER TABLE jobs ADD COLUMN IF NOT EXISTS description TEXT;                                                                       
                                                                                                                                   
 -- Document column sources                                                                                                        
 COMMENT ON COLUMN jobs.language IS 'Source: PredictLeads Job Language column';                                                    
 COMMENT ON COLUMN jobs.description IS 'Source: PredictLeads Description column. For future skills extraction.';                   
 COMMENT ON COLUMN jobs.required_skills IS 'WARNING: Contains PredictLeads Keywords (tags), NOT parsed job skills';                
                                                                                                                                   
 Document existing company columns:                                                                                                
                                                                                                                                   
 COMMENT ON COLUMN companies.career_level_key IS 'DEPRECATED: 100% NULL, no data source exists';                                   
 COMMENT ON COLUMN companies.profession_keys IS 'DEPRECATED: 100% NULL, no data source exists';                                    
 COMMENT ON COLUMN companies.tech_stack IS 'FUTURE: To be populated via crawl4ai';                                                 
 COMMENT ON COLUMN companies.visa_sponsorship IS 'FUTURE: To be populated via crawl4ai';                                           
 COMMENT ON COLUMN companies.work_env_type IS 'FUTURE: To be populated via crawl4ai';                                              
 COMMENT ON COLUMN companies.required_skills IS 'LEGACY: LLM-seeded, skills now on jobs table';                                    
                                                                                                                                   
 ---                                                                                                                               
 Files to Modify (Summary)                                                                                                         
 #: 1                                                                                                                              
 Repository: Supabase                                                                                                              
 File: SQL migration                                                                                                               
 Change Type: Add language, description columns to jobs                                                                            
 ────────────────────────────────────────                                                                                          
 #: 2                                                                                                                              
 Repository: company-enrichment-tool                                                                                               
 File: src/models/canonical_job.py                                                                                                 
 Change Type: Add language, description fields + WARNING comment                                                                   
 ────────────────────────────────────────                                                                                          
 #: 3                                                                                                                              
 Repository: company-enrichment-tool                                                                                               
 File: src/providers/predictleads_xlsx/job_mapper.py                                                                               
 Change Type: Add extractions + strengthen docstring                                                                               
 ────────────────────────────────────────                                                                                          
 #: 4                                                                                                                              
 Repository: company-enrichment-tool                                                                                               
 File: src/providers/predictleads_xlsx/ingestion.py                                                                                
 Change Type: Add NOTE comment                                                                                                     
 ────────────────────────────────────────                                                                                          
 #: 5                                                                                                                              
 Repository: career-advisor-bot                                                                                                    
 File: services/tiering/company_tiering_service.py                                                                                 
 Change Type: Add INVARIANT + WARNING comments                                                                                     
 ────────────────────────────────────────                                                                                          
 #: 6                                                                                                                              
 Repository: career-advisor-bot                                                                                                    
 File: services/filtering/fact_filter_service.py                                                                                   
 Change Type: Add comment                                                                                                          
 ────────────────────────────────────────                                                                                          
 #: 7                                                                                                                              
 Repository: career-advisor-bot                                                                                                    
 File: backend/INVARIANTS.md                                                                                                       
 Change Type: Update Known Issues                                                                                                  
 ────────────────────────────────────────                                                                                          
 #: 8                                                                                                                              
 Repository: career-advisor-bot                                                                                                    
 File: tests/invariants/test_architecture_boundaries.py                                                                            
 Change Type: Add description invariant test                                                                                       
 ────────────────────────────────────────                                                                                          
 #: 9                                                                                                                              
 Repository: Supabase                                                                                                              
 File: SQL comments                                                                                                                
 Change Type: Add column documentation                                                                                             
 Execution order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9                                                                                
                                                                                                                                   
 ---                                                                                                                               
 Verification                                                                                                                      
                                                                                                                                   
 1. After Supabase migration:                                                                                                      
                                                                                                                                   
 -- Verify columns exist                                                                                                           
 SELECT column_name FROM information_schema.columns                                                                                
 WHERE table_name = 'jobs' AND column_name IN ('language', 'description');                                                         
                                                                                                                                   
 2. After ingestion changes:                                                                                                       
                                                                                                                                   
 cd /Users/amritabhui/Desktop/company-enrichment-tool                                                                              
 source venv/bin/activate                                                                                                          
 python scripts/ingest_predictleads_xlsx.py --dry-run "/Users/amritabhui/Downloads/PredictLeads_EnrichedReport_19.12.2025.xlsx"    
                                                                                                                                   
 3. After real ingestion - verify population rates:                                                                                
                                                                                                                                   
 -- Expect ~99% non-null for language                                                                                              
 SELECT                                                                                                                            
   COUNT(*) as total,                                                                                                              
   COUNT(language) as with_language,                                                                                               
   ROUND(100.0 * COUNT(language) / COUNT(*), 1) as pct_language                                                                    
 FROM jobs;                                                                                                                        
                                                                                                                                   
 -- Expect ~99% non-null for description                                                                                           
 SELECT                                                                                                                            
   COUNT(*) as total,                                                                                                              
   COUNT(description) as with_description,                                                                                         
   ROUND(100.0 * COUNT(description) / COUNT(*), 1) as pct_description                                                              
 FROM jobs;                                                                                                                        
                                                                                                                                   
 4. Invariant test (backend):                                                                                                      
                                                                                                                                   
 Add to tests/invariants/test_architecture_boundaries.py:                                                                          
 def test_job_description_not_used_in_tiering():                                                                                   
     """                                                                                                                           
     INVARIANT: jobs.description is persisted but NOT used in tiering/scoring.                                                     
     It exists for future skills extraction only.                                                                                  
     """                                                                                                                           
     tiering_source = Path("services/tiering/company_tiering_service.py").read_text()                                              
     assert ".description" not in tiering_source or "# description" in tiering_source                                              
                                                                                                                                   
 5. Grep for defensive comments:                                                                                                   
                                                                                                                                   
 grep -r "WARNING.*Keywords" /Users/amritabhui/Desktop/company-enrichment-tool/src/                                                
 grep -r "INVARIANT.*language" /Users/amritabhui/Desktop/career-advisor-bot/backend/services/                                      
                                                                                                                                   
 ---                                                                                                                               
 Generated: 2026-01-17                                                                                                             
 Decisions: Ingest Job Language ✅, Ingest Job Description ✅ 



 -------------------------------------------------------
 Summary: The Data Reconciliation Journey                                                                                         
                                                                                                                                   
  The Problem We Discovered                                                                                                        
                                                                                                                                   
  We had three disconnected layers that weren't properly aligned:                                                                  
                                                                                                                                   
  PredictLeads Excel (source data)                                                                                                 
          ↓                                                                                                                        
  company-enrichment-tool (ingestion pipeline)                                                                                     
          ↓                                                                                                                        
  Supabase (database)                                                                                                              
          ↓                                                                                                                        
  career-advisor-bot backend (business logic)                                                                                      
                                                                                                                                   
  Key findings from the audit:                                                                                                     
  Finding: Job Language column exists in Excel but NOT ingested                                                                    
  Severity: CRITICAL                                                                                                               
  What It Meant: Language filtering fell back to company-level only                                                                
  ────────────────────────────────────────                                                                                         
  Finding: Description column exists but NOT used                                                                                  
  Severity: HIGH                                                                                                                   
  What It Meant: required_skills contains Keywords tags, not real skills                                                           
  ────────────────────────────────────────                                                                                         
  Finding: required_skills is misnamed                                                                                             
  Severity: HIGH                                                                                                                   
  What It Meant: Contains PredictLeads "Keywords" (tags like "Internship"), not actual job skills                                  
  ────────────────────────────────────────                                                                                         
  Finding: Technology Detections sheet ignored                                                                                     
  Severity: MEDIUM                                                                                                                 
  What It Meant: tech_stack not populated from PredictLeads                                                                        
  ────────────────────────────────────────                                                                                         
  Finding: career_level_key, profession_keys are 100% NULL                                                                         
  Severity: MEDIUM                                                                                                                 
  What It Meant: No data source exists for these fields                                                                            
  What We Did                                                                                                                      
                                                                                                                                   
  Phase 1: Audit & Documentation                                                                                                   
  - Created PREDICTLEADS_RECONCILIATION.md - full column-by-column analysis                                                        
  - Created DATA_RECONCILIATION_CONTRACT.md - field-by-field source classification                                                 
  - Created backend/INVARIANTS.md - authoritative system contract                                                                  
  - Created architecture boundary tests to enforce invariants                                                                      
                                                                                                                                   
  Phase 2: Ingestion Alignment (just completed)                                                                                    
                                                                                                                                   
  We made documentation and mapping fixes only (no logic changes):                                                                 
  Repository: Supabase                                                                                                             
  File: migrations/002_add_job_language_description.sql                                                                            
  Change: Add language, description columns to jobs                                                                                
  ────────────────────────────────────────                                                                                         
  Repository: company-enrichment-tool                                                                                              
  File: canonical_job.py                                                                                                           
  Change: Add language, description fields + WARNING on required_skills                                                            
  ────────────────────────────────────────                                                                                         
  Repository: company-enrichment-tool                                                                                              
  File: job_mapper.py                                                                                                              
  Change: Extract Job Language and Description from Excel                                                                          
  ────────────────────────────────────────                                                                                         
  Repository: company-enrichment-tool                                                                                              
  File: ingestion.py                                                                                                               
  Change: Document skipped sheets                                                                                                  
  ────────────────────────────────────────                                                                                         
  Repository: career-advisor-bot                                                                                                   
  File: company_tiering_service.py                                                                                                 
  Change: Add INVARIANT + WARNING comments                                                                                         
  ────────────────────────────────────────                                                                                         
  Repository: career-advisor-bot                                                                                                   
  File: fact_filter_service.py                                                                                                     
  Change: Document language source                                                                                                 
  ────────────────────────────────────────                                                                                         
  Repository: career-advisor-bot                                                                                                   
  File: INVARIANTS.md                                                                                                              
  Change: Update Known Issues                                                                                                      
  ────────────────────────────────────────                                                                                         
  Repository: career-advisor-bot                                                                                                   
  File: test_architecture_boundaries.py                                                                                            
  Change: Add NOTE about description                                                                                               
  What This Enables (Future)                                                                                                       
                                                                                                                                   
  Now that language and description are ingested:                                                                                  
                                                                                                                                   
  1. Job-level language filtering can be implemented (currently uses company-level fallback)                                       
  2. Real skills extraction from job descriptions becomes possible (currently required_skills is just keyword tags)                
                                                                                                                                   
  What We Explicitly Did NOT Do                                                                                                    
                                                                                                                                   
  - No logic changes to filtering or tiering                                                                                       
  - No new architectures or abstractions                                                                                           
  - No schema redesigns                                                                                                            
  - No deletion of existing columns (only documentation)                                                                           
                                                                                                                                   
  This was a data reconciliation and contract exercise, not a system redesign. 


  ------------------------------
  Pending (Optional):                                                                                                              
  - Re-ingestion needed for jobs.language and jobs.description fields (currently NULL)                                             
  - crawl4ai enrichment is stubbed (not implemented)  






  ----------------------------------------------------
  To see Tier A companies in London, change your target_role to one of these (which have open jobs in London UK):                  
  - "Machine Learning Engineer" (2 jobs)                                                                                           
  - "Product Engineer" (1 job)                                                                                                     
  - "Cloud Engineer" (1 job)                                                                                                       
                                                                                                                                   
  Your iOS Engineer role has no open jobs in London UK - only in Lagos, Glasgow, Birmingham.                                       
                                                                                                                                   
  The tiering system is working correctly. Tier A requires an actual job title match - no iOS jobs in London = no Tier A.     

  




  Update(routes/chat_routes.py)                                                                                                    
  ⎿  Added 14 lineI would s, removed 1 line                                                                                                
      165                       context["authenticated"] = is_auth                                                                 
      166                                                                                                                          
      167                   # Extract conversation data                                                                            
      168 -                raw_profile = existing_state.values.get("profile", {})                                                  
      168 +                checkpoint_profile = existing_state.values.get("profile", {})                                           
      169                   messages = existing_state.values.get("messages", [])                                                   
      170                   last_interaction = existing_state.values.get("last_interaction")                                       
      171                                                                                                                          
      172 +                 # FIX: Always load fresh profile from database for authenticated returning users                       
      173 +                 raw_profile = checkpoint_profile                                                                       
      174 +                 if current_user:                                                                                       
      175 +                     logger.info(f"🔄 INIT: Loading fresh profile from database for returning user")                    
      176 +                     db_profile = await get_user_profile(user_id)                                                       
      177 +                     if db_profile:                                                                                     
      178 +                         # Remove metadata fields and use database profile (most current)                               
      179 +                         metadata_fields = ['id', 'created_at', 'updated_at', 'user_id']                                
      180 +                         raw_profile = {k: v for k, v in db_profile.items() if k not in metadata_fields and v is        
          + not None}                                                                                                              
      181 +                         logger.info(f"   - Database profile loaded: {list(raw_profile.keys())}")                       
      182 +                     else:                                                                                              
      183 +                         logger.info(f"   - No database profile, using checkpoint profile")                             
      184 +                                                                                                                  



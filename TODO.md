The architectural gap

  CURRENT:  Extraction → Normalization → [gap] → Scoring → Generic reasons

  TARGET:   Extraction → Normalization → SYNTHESIS → Scoring → Personalized reasons
                                            ↑
                                      Missing layer that:
                                      1. Identifies PRIMARY_SIGNAL
                                      2. Computes CAREER_VECTOR
                                      3. Clusters INDUSTRY_FIT
                                      4. Produces TRAJECTORY score
                                      5. Feeds into match reason generation

  The pieces exist scattered across 3-4 services. What's missing is the orchestration — a synthesis node that runs between normalization and
   search, creates a career_profile_synthesis object, and passes it downstream so scoring and reasons can reference it.
export interface ExperienceEntry {
  title: string | null
  company: string | null
  start_date: string | null
  end_date: string | null
  description: string | null
}

export interface EducationEntry {
  degree: string | null
  institution: string | null
  year: string | null
}

export interface ProjectEntry {
  name: string | null
  description: string | null
  technologies: string[]
  url: string | null
}

export interface ResumeParseResponse {
  full_name: string | null
  email: string | null
  phone: string | null
  summary: string | null
  skills: string[]
  experience: ExperienceEntry[]
  education: EducationEntry[]
  projects: ProjectEntry[]
  certifications: string[]
  raw_text: string
}

export interface JobParseResponse {
  job_title: string | null
  required_skills: string[]
  preferred_skills: string[]
  certifications: string[]
  experience_level: string | null
  experience_years: number | null
  education_requirements: string[]
  employment_type: string | null
}

export interface AtsScoreDetail {
  total: number
  keyword_match: number
  format_score: number
  section_score: number
}

export interface SkillGapDetail {
  matching: string[]
  missing: string[]
  additional: string[]
  match_rate: number
}

export interface PreferredSkillsDetail {
  preferred_skills: string[]
  matching: string[]
  missing: string[]
}

export interface FullAnalysisResponse {
  overall_score: number
  ats_score: AtsScoreDetail
  semantic_score: number
  skill_gap: SkillGapDetail
  preferred_skills: PreferredSkillsDetail
  resume: ResumeParseResponse
  job: JobParseResponse
  recommendations: string[]
}

export interface HealthResponse {
  status: string
  model_loaded: boolean
  environment: string
}

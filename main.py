"""
OPERATION TANGO - FastAPI MVP
Quick API to serve veteran career matches
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from supabase import create_client
from dotenv import load_dotenv
import os
from collections import defaultdict

# Load environment
load_dotenv()
app = FastAPI(title="Operation Tango API", version="1.0.0")

# Enable CORS for web access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Supabase client
supabase = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_ANON_KEY')
)

# Request/Response Models
class VeteranProfile(BaseModel):
    mos_code: str
    branch: str = "Army"
    years_served: int = 4
    rank: Optional[str] = None
    security_clearance: Optional[str] = None
    desired_location: Optional[str] = None

class CareerMatch(BaseModel):
    occupation_title: str
    onet_code: str
    match_percentage: float
    skills_matched: int
    total_skills: int
    avg_importance: float
    match_quality: str
    matched_skills: List[str]

class MatchResponse(BaseModel):
    veteran_mos: str
    total_matches: int
    excellent_matches: int
    good_matches: int
    top_matches: List[CareerMatch]

# MOS to Skills Mapping
MOS_SKILLS = {
    "11B": {
        "title": "Infantry",
        "skills": ["Leadership", "Time Management", "Critical Thinking", 
                  "Coordination", "Active Listening", "Speaking", 
                  "Instructing", "Judgment and Decision Making"]
    },
    "35F": {
        "title": "Intelligence Analyst",
        "skills": ["Critical Thinking", "Complex Problem Solving", 
                  "Reading Comprehension", "Writing", "Active Listening", 
                  "Systems Analysis", "Judgment and Decision Making"]
    },
    "68W": {
        "title": "Combat Medic",
        "skills": ["Critical Thinking", "Active Listening", "Service Orientation",
                  "Social Perceptiveness", "Coordination", "Time Management", 
                  "Instructing"]
    },
    "25B": {
        "title": "Information Technology Specialist",
        "skills": ["Complex Problem Solving", "Critical Thinking", "Troubleshooting",
                  "Systems Analysis", "Programming", "Technology Design",
                  "Operations Analysis"]
    },
    "92A": {
        "title": "Automated Logistical Specialist",
        "skills": ["Management of Material Resources", "Coordination", "Time Management",
                  "Critical Thinking", "Mathematics", "Service Orientation", "Negotiation"]
    },
    "88M": {
        "title": "Motor Transport Operator",
        "skills": ["Operation and Control", "Time Management", "Coordination",
                  "Operations Monitoring", "Critical Thinking", "Active Listening"]
    },
    "42A": {
        "title": "Human Resources Specialist",
        "skills": ["Active Listening", "Speaking", "Writing", "Service Orientation",
                  "Time Management", "Critical Thinking", "Social Perceptiveness"]
    },
    "91B": {
        "title": "Wheeled Vehicle Mechanic",
        "skills": ["Troubleshooting", "Repairing", "Equipment Maintenance",
                  "Critical Thinking", "Complex Problem Solving", "Quality Control Analysis"]
    }
}

@app.get("/")
def read_root():
    """Welcome endpoint"""
    return {
        "message": "Operation Tango API",
        "version": "1.0.0",
        "endpoints": [
            "/match - Match veteran to careers",
            "/mos-list - List available MOS codes",
            "/skills/{mos_code} - Get skills for an MOS",
            "/stats - Database statistics"
        ]
    }

@app.get("/mos-list")
def list_mos_codes():
    """List all available MOS codes"""
    return {
        "available_mos": [
            {"code": code, "title": data["title"], "skill_count": len(data["skills"])}
            for code, data in MOS_SKILLS.items()
        ]
    }

@app.get("/skills/{mos_code}")
def get_mos_skills(mos_code: str):
    """Get skills for a specific MOS"""
    if mos_code not in MOS_SKILLS:
        raise HTTPException(status_code=404, detail=f"MOS code {mos_code} not found")
    
    return {
        "mos_code": mos_code,
        "title": MOS_SKILLS[mos_code]["title"],
        "skills": MOS_SKILLS[mos_code]["skills"]
    }

@app.post("/match", response_model=MatchResponse)
async def match_veteran(profile: VeteranProfile):
    """Match a veteran to civilian careers"""
    
    # Get MOS skills
    if profile.mos_code not in MOS_SKILLS:
        raise HTTPException(status_code=404, detail=f"MOS code {profile.mos_code} not found")
    
    mos_data = MOS_SKILLS[profile.mos_code]
    skills_list = mos_data["skills"]
    
    # Track matches
    occupation_matches = defaultdict(lambda: {
        'title': '',
        'skills_matched': set(),
        'importance_scores': []
    })
    
    # Query database for each skill
    for skill in skills_list:
        try:
            response = supabase.table('onet_skills')\
                .select('onet_soc_code, occupation_title, importance_score')\
                .eq('skill_name', skill)\
                .gte('importance_score', 3.5)\
                .execute()
            
            for job in response.data:
                code = job['onet_soc_code']
                occupation_matches[code]['title'] = job['occupation_title']
                occupation_matches[code]['skills_matched'].add(skill)
                occupation_matches[code]['importance_scores'].append(job['importance_score'])
        except Exception as e:
            print(f"Error querying skill {skill}: {e}")
    
    # Calculate match metrics
    matches = []
    for code, data in occupation_matches.items():
        num_skills_matched = len(data['skills_matched'])
        match_percentage = (num_skills_matched / len(skills_list)) * 100
        avg_importance = sum(data['importance_scores']) / len(data['importance_scores'])
        
        # Determine match quality
        if match_percentage >= 75:
            quality = "🟢 EXCELLENT"
        elif match_percentage >= 50:
            quality = "🟡 GOOD"
        else:
            quality = "🔵 MODERATE"
        
        matches.append({
            'occupation_title': data['title'],
            'onet_code': code,
            'match_percentage': round(match_percentage, 1),
            'skills_matched': num_skills_matched,
            'total_skills': len(skills_list),
            'avg_importance': round(avg_importance, 2),
            'match_quality': quality,
            'matched_skills': list(data['skills_matched'])
        })
    
    # Sort by match quality
    matches.sort(key=lambda x: (x['skills_matched'], x['avg_importance']), reverse=True)
    
    # Calculate summary stats
    excellent = sum(1 for m in matches if m['match_percentage'] >= 75)
    good = sum(1 for m in matches if 50 <= m['match_percentage'] < 75)
    
    # Prepare response
    return MatchResponse(
        veteran_mos=f"{profile.mos_code} - {mos_data['title']}",
        total_matches=len(matches),
        excellent_matches=excellent,
        good_matches=good,
        top_matches=[CareerMatch(**m) for m in matches[:20]]
    )

@app.get("/stats")
async def get_database_stats():
    """Get database statistics"""
    try:
        skills_count = supabase.table('onet_skills').select('id', count='exact').execute()
        knowledge_count = supabase.table('onet_knowledge').select('id', count='exact').execute()
        
        # Get unique counts using distinct queries
        unique_occupations = supabase.table('onet_skills')\
            .select('onet_soc_code')\
            .execute()
        
        unique_skills = supabase.table('onet_skills')\
            .select('skill_name')\
            .execute()
        
        # Count uniques
        unique_occ_count = len(set(r['onet_soc_code'] for r in unique_occupations.data))
        unique_skill_count = len(set(r['skill_name'] for r in unique_skills.data))
        
        return {
            "database_status": "operational",
            "total_skill_records": skills_count.count if hasattr(skills_count, 'count') else 0,
            "total_knowledge_records": knowledge_count.count if hasattr(knowledge_count, 'count') else 0,
            "unique_occupations": unique_occ_count,
            "unique_skills": unique_skill_count,
            "available_mos_codes": len(MOS_SKILLS)
        }
    except Exception as e:
        return {
            "database_status": "error",
            "error": str(e)
        }

@app.get("/top-skills")
async def get_top_veteran_skills():
    """Get the most valuable veteran skills"""
    
    military_skills = [
        'Leadership', 'Time Management', 'Critical Thinking',
        'Active Listening', 'Complex Problem Solving', 'Coordination'
    ]
    
    skill_stats = []
    for skill in military_skills:
        try:
            response = supabase.table('onet_skills')\
                .select('onet_soc_code, importance_score')\
                .eq('skill_name', skill)\
                .gte('importance_score', 3.5)\
                .execute()
            
            if response.data:
                occupations_count = len(response.data)
                avg_importance = sum(r['importance_score'] for r in response.data) / len(response.data)
                high_importance = sum(1 for r in response.data if r['importance_score'] >= 4.0)
                
                skill_stats.append({
                    'skill': skill,
                    'required_by_occupations': occupations_count,
                    'avg_importance': round(avg_importance, 2),
                    'high_importance_count': high_importance
                })
        except:
            pass
    
    # Sort by number of occupations
    skill_stats.sort(key=lambda x: x['required_by_occupations'], reverse=True)
    
    return {
        "top_veteran_skills": skill_stats,
        "most_valuable": skill_stats[0] if skill_stats else None
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
import httpx
from typing import List, Optional, Dict, Any
from config.settings import settings
from models.schemas import Candidate, CandidateDetail, MeetingRecordItem

class MeetgateAPIService:
    def __init__(self):
        self.base_url = settings.meetgate_api_base_url
        self.bearer_token = settings.meetgate_bearer_token
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def get_meeting_candidates(self, meeting_id: str) -> List[Candidate]:
        """Görüşmedeki tüm adayları getir"""
        url = f"{self.base_url}/MeetingInvitation/GetMeetingInvitationList"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
            "Authorization": f"Bearer {self.bearer_token}",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:144.0) Gecko/20100101 Firefox/144.0"
        }
        params = {"meetingId": meeting_id}
        
        try:
            response = await self.client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            # Parse candidates
            candidates = []
            for item in data.get("data", []):
                # Handle nested score values
                char_score = item.get("characteristicFeatureScore")
                if isinstance(char_score, dict):
                    char_score = char_score.get("parsedValue", 0)
                
                crit_score = item.get("criterionScore")
                if isinstance(crit_score, dict):
                    crit_score = crit_score.get("parsedValue", 0)
                
                avg_score = item.get("avarageScore")
                if isinstance(avg_score, dict):
                    avg_score = avg_score.get("parsedValue", 0)
                
                candidates.append(Candidate(
                    id=item["id"],
                    name=item["name"],
                    surname=item["surname"],
                    email=item["email"],
                    statusText=item["statusText"],
                    characteristicFeatureScore=float(char_score) if char_score else 0.0,
                    criterionScore=float(crit_score) if crit_score else 0.0,
                    avarageScore=float(avg_score) if avg_score else 0.0,
                    sentimentAnalysisComment=item.get("sentimentAnalysisComment")
                ))
            
            return candidates
        
        except Exception as e:
            print(f"Error fetching candidates: {e}")
            raise
    
    async def get_candidate_detail(self, candidate_id: str) -> CandidateDetail:
        """Aday detaylarını getir (sorular, cevaplar, puanlar)"""
        url = f"{self.base_url}/MeetingRecord/GetMeetingRecordList"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "tr-TR,tr;q=0.8,en-US;q=0.5,en;q=0.3",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Authorization": f"Bearer {self.bearer_token}",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:144.0) Gecko/20100101 Firefox/144.0",
            "Origin": "https://admin.meetgate.ai",
            "Referer": "https://admin.meetgate.ai/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site"
        }
        params = {"meetingInvitationId": candidate_id}
        
        try:
            response = await self.client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            meeting_data = data.get("data", {})
            
            # Parse meeting record items
            items = []
            for item in meeting_data.get("meetingRecordItemList", []):
                score_val = item.get("score")
                if isinstance(score_val, dict):
                    score_val = score_val.get("parsedValue", 0)
                
                items.append(MeetingRecordItem(
                    id=item["id"],
                    givenAnswer=item["givenAnswer"],
                    meetingQuestionTitle=item["meetingQuestionTitle"],
                    meetingQuestionDescription=item["meetingQuestionDescription"],
                    score=float(score_val) if score_val else 0.0,
                    scoreAnalysisReason=item["scoreAnalysisReason"],
                    weight=item["weight"],
                    sortId=item["sortId"]
                ))
            
            return CandidateDetail(
                meetingInvitationId=meeting_data["meetingInvitationId"],
                totalScore=meeting_data["totalScore"],
                meetingRecordItemList=items
            )
        
        except Exception as e:
            print(f"Error fetching candidate detail: {e}")
            raise
    
    async def get_top_candidates(
        self, 
        meeting_id: str, 
        limit: int = 5,
        sort_by: str = "avarageScore"
    ) -> List[Candidate]:
        """En yüksek puanlı adayları getir"""
        candidates = await self.get_meeting_candidates(meeting_id)
        
        # Sort based on criteria
        if sort_by == "characteristicFeatureScore":
            candidates.sort(key=lambda x: x.characteristicFeatureScore, reverse=True)
        elif sort_by == "criterionScore":
            candidates.sort(key=lambda x: x.criterionScore, reverse=True)
        else:  # default to average score
            candidates.sort(key=lambda x: x.avarageScore, reverse=True)
        
        return candidates[:limit]
    
    async def compare_candidates_by_competency(
        self,
        candidate_ids: List[str],
        competency_keyword: str
    ) -> Dict[str, Any]:
        """
        Adayları belirli bir yetkinliğe göre karşılaştır
        competency_keyword: "iletişim", "müşteri odaklılık", "analitik düşünme" vs.
        """
        results = []
        
        for candidate_id in candidate_ids:
            try:
                detail = await self.get_candidate_detail(candidate_id)
                
                # Yetkinlikle ilgili soruları bul
                relevant_scores = []
                for item in detail.meetingRecordItemList:
                    # Check if competency keyword is in question or description
                    if (competency_keyword.lower() in item.meetingQuestionTitle.lower() or
                        competency_keyword.lower() in item.meetingQuestionDescription.lower()):
                        relevant_scores.append(item.score)
                
                # Calculate average for this competency
                avg_competency_score = sum(relevant_scores) / len(relevant_scores) if relevant_scores else 0
                
                results.append({
                    "candidate_id": candidate_id,
                    "competency": competency_keyword,
                    "score": avg_competency_score,
                    "relevant_question_count": len(relevant_scores)
                })
            
            except Exception as e:
                print(f"Error processing candidate {candidate_id}: {e}")
                continue
        
        # Sort by score
        results.sort(key=lambda x: x["score"], reverse=True)
        
        return {
            "competency": competency_keyword,
            "candidates": results,
            "top_candidate": results[0] if len(results) > 0 else None
        }
    
    async def get_candidate_characteristics(self, candidate_id: str) -> Dict[str, Any]:
        """Aday yetkinlik/karakteristik özelliklerini getir"""
        url = f"{self.base_url}/MeetingInvitation/MeetingInvitationCharacteristicFeature"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "tr-TR,tr;q=0.8,en-US;q=0.5,en;q=0.3",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Authorization": f"Bearer {self.bearer_token}",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:144.0) Gecko/20100101 Firefox/144.0",
            "Origin": "https://admin.meetgate.ai",
            "Referer": "https://admin.meetgate.ai/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site"
        }
        params = {"MeetingInvitationId": candidate_id}
        
        try:
            response = await self.client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            return data
        
        except Exception as e:
            print(f"Error fetching candidate characteristics: {e}")
            return {"data": []}
    
    def _extract_score_value(self, score_data):
        """Score değerini normalize et (basit sayı veya {source, parsedValue} objesi)"""
        if isinstance(score_data, dict):
            return float(score_data.get("parsedValue", 0))
        return float(score_data) if score_data else 0.0
    
    async def compare_candidates_by_characteristic(
        self,
        candidate_ids: List[str],
        competency_name: str
    ) -> Dict[str, Any]:
        """
        Adayları karakteristik endpoint'inden gelen yetkinlik skorlarına göre karşılaştır
        competency_name: "Müşteri Odaklılık", "İletişim Becerileri", "Analitik Düşünme" vs.
        """
        results = []
        
        for candidate_id in candidate_ids:
            try:
                characteristics = await self.get_candidate_characteristics(candidate_id)
                
                # Yetkinlik skorunu bul
                competency_score = 0.0
                found_competency = False
                
                if "data" in characteristics and "meetingInvitationCharacteristicFeatureItemList" in characteristics["data"]:
                    for item in characteristics["data"]["meetingInvitationCharacteristicFeatureItemList"]:
                        if item["name"].lower() == competency_name.lower():
                            competency_score = self._extract_score_value(item["score"])
                            found_competency = True
                            break
                
                results.append({
                    "candidate_id": candidate_id,
                    "competency": competency_name,
                    "score": competency_score,
                    "found": found_competency
                })
            
            except Exception as e:
                print(f"Error processing candidate {candidate_id}: {e}")
                results.append({
                    "candidate_id": candidate_id,
                    "competency": competency_name,
                    "score": 0.0,
                    "found": False,
                    "error": str(e)
                })
        
        # Skora göre sırala (yüksekten düşüğe)
        results.sort(key=lambda x: x["score"], reverse=True)
        
        return {
            "competency": competency_name,
            "candidates": results,
            "top_candidate": results[0] if results else None,
            "comparison_type": "characteristic_based"
        }
    
    async def close(self):
        await self.client.aclose()
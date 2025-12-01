import json
import re
from typing import Dict, Any, List, Optional
from groq import Groq
from services.meetgate_api import MeetgateAPIService
from services.context_manager import ContextManager
from models.prompts import SYSTEM_PROMPT, get_competency_from_query
from models.schemas import ConversationContext
from config.settings import settings

class VannaChatbotService:
    def __init__(self):
        self.groq = Groq(api_key=settings.groq_api_key)
        self.meetgate_api = MeetgateAPIService()
        self.context_manager = ContextManager()
    
    def _build_conversation_history(self, context: ConversationContext) -> List[Dict]:
        """Konuşma geçmişini Groq format'ına çevir"""
        messages = []
        
        for entry in context.history[-5:]:  # Son 5 mesaj
            messages.append({
                "role": "user",
                "content": entry["user"]
            })
            messages.append({
                "role": "assistant",
                "content": entry["assistant"]
            })
        
        return messages
    
    async def _execute_function(
        self,
        function_name: str,
        parameters: Dict[str, Any],
        context: ConversationContext
    ) -> Dict[str, Any]:
        """Groq'un seçtiği fonksiyonu çalıştır"""
        
        if function_name == "get_top_candidates":
            limit = parameters.get("limit", 5)
            sort_by = parameters.get("sort_by", "avarageScore")
            
            candidates = await self.meetgate_api.get_top_candidates(
                meeting_id=context.meeting_id,
                limit=limit,
                sort_by=sort_by
            )
            
            # Update context
            self.context_manager.update_context(
                context.conversation_id,
                current_candidates=[c.id for c in candidates],
                last_query_type="ranking"
            )
            
            return {
                "function": function_name,
                "result": [c.model_dump() for c in candidates]
            }
        
        elif function_name == "get_candidate_detail":
            candidate_id = parameters.get("candidate_id")
            
            detail = await self.meetgate_api.get_candidate_detail(candidate_id)
            
            # Update context
            self.context_manager.update_context(
                context.conversation_id,
                current_candidate_id=candidate_id,
                last_query_type="detail"
            )
            
            return {
                "function": function_name,
                "result": detail.model_dump()
            }
        
        elif function_name == "compare_candidates_competency":
            candidate_ids = parameters.get("candidate_ids", [])
            competency = parameters.get("competency", "")
            
            # Use context candidates if not provided
            if not candidate_ids and context.current_candidates:
                candidate_ids = context.current_candidates
            
            comparison = await self.meetgate_api.compare_candidates_by_competency(
                candidate_ids=candidate_ids,
                competency_keyword=competency
            )
            
            return {
                "function": function_name,
                "result": comparison
            }
        
        elif function_name == "compare_candidates_by_characteristic":
            candidate_ids = parameters.get("candidate_ids", [])
            competency_name = parameters.get("competency_name", "")
            
            # Use context candidates if not provided
            if not candidate_ids and context.current_candidates:
                candidate_ids = context.current_candidates
            
            comparison = await self.meetgate_api.compare_candidates_by_characteristic(
                candidate_ids=candidate_ids,
                competency_name=competency_name
            )
            
            return {
                "function": function_name,
                "result": comparison
            }
        
        elif function_name == "get_candidate_characteristics":
            candidate_id = parameters.get("candidate_id")
            
            characteristics = await self.meetgate_api.get_candidate_characteristics(candidate_id)
            
            return {
                "function": function_name,
                "result": characteristics
            }
        
        else:
            return {"error": f"Unknown function: {function_name}"}
    
    def _parse_groq_tool_calls(self, response_content: str) -> List[Dict]:
        """Groq'un tool call'larını parse et"""
        tool_calls = []
        
        # Groq'un function call formatını parse et
        if "get_top_candidates" in response_content:
            tool_calls.append({
                "name": "get_top_candidates",
                "parameters": {"limit": 5, "sort_by": "avarageScore"}
            })
        elif "get_candidate_detail" in response_content:
            # Basit parsing - gerçek implementasyonda daha sofistike olmalı
            tool_calls.append({
                "name": "get_candidate_detail", 
                "parameters": {"candidate_id": "example_id"}
            })
        elif "compare_candidates_by_characteristic" in response_content:
            tool_calls.append({
                "name": "compare_candidates_by_characteristic",
                "parameters": {"competency_name": "Müşteri Odaklılık"}
            })
        
        return tool_calls
    
    def _format_candidates_with_links(self, candidates: List[Dict]) -> str:
        """Format candidates list with clickable links to admin panel"""
        if not candidates:
            return "Hiç aday bulunamadı."
        
        response = "En yüksek puanlı adaylar:\n"
        for i, candidate in enumerate(candidates[:5], 1):
            name = candidate.get('name', 'Bilinmeyen')
            surname = candidate.get('surname', '')
            score = candidate.get('avarageScore', 0)
            candidate_id = candidate.get('id', '')
            
            full_name = f"{name} {surname}".strip()
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            
            response += f"{i}. **{full_name}** ({score:.2f} puan) - [Detay]({admin_url})\n"
        
        response += "\nDetaylı analiz için Detay linklerini tıklayabilirsiniz.\n\n"
        response += "Hangi adayın yetkinlik skorlarını görmek istersiniz?"
        
        return response
    
    def _format_competency_analysis_with_links(self, result: Dict[str, Any], candidates: List[Dict]) -> str:
        """Format competency analysis results with clickable links"""
        if not result or "result" not in result:
            return "Yetkinlik analizi yapılamadı."
        
        analysis_data = result["result"]
        competency = analysis_data.get("competency", "Bilinmeyen Yetkinlik")
        candidates_data = analysis_data.get("candidates", [])
        
        if not candidates_data:
            return f"{competency} yetkinliği için analiz sonucu bulunamadı."
        
        # Create a mapping of candidate IDs to names
        candidate_names = {}
        for candidate in candidates:
            candidate_names[candidate.get('id', '')] = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
        
        # Find top candidate(s)
        top_score = candidates_data[0].get("score", 0)
        top_candidates = [c for c in candidates_data if c.get("score", 0) == top_score]
        
        response = f"{competency} yetkinliği analiz sonuçları:\n\n"
        
        if len(top_candidates) == 1:
            top_candidate = top_candidates[0]
            candidate_id = top_candidate.get("candidate_id", "")
            candidate_name = candidate_names.get(candidate_id, "Bilinmeyen")
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            response += f"Bu adaylar arasında {competency} yetkinliğinde en yüksek puanı alan aday [**{candidate_name}**]({admin_url}) olup, {top_score} puan almıştır.\n\n"
        else:
            top_names_with_links = []
            for candidate in top_candidates:
                candidate_id = candidate.get("candidate_id", "")
                candidate_name = candidate_names.get(candidate_id, "Bilinmeyen")
                admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
                top_names_with_links.append(f"[**{candidate_name}**]({admin_url})")
            
            response += f"Bu adaylar arasında {competency} yetkinliğinde en yüksek puanı alan adaylar {' ve '.join(top_names_with_links)} olup, her ikisi de {top_score} puan almışlardır.\n\n"
        
        response += f"Adayların {competency} puanlarının sıralaması:\n"
        for i, candidate in enumerate(candidates_data, 1):
            candidate_id = candidate.get("candidate_id", "")
            candidate_name = candidate_names.get(candidate_id, "Bilinmeyen")
            score = candidate.get("score", 0)
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            response += f"{i}. [**{candidate_name}**]({admin_url}) - {score} puan\n"
        
        response += f"\nBu sonuçlar, en yüksek puanlı adayların {competency.lower()} yetkinliğinde diğer adaylara göre daha güçlü olduklarını göstermektedir."
        
        return response
    
    def _format_competency_analysis_new(self, candidates_with_competencies: List[Dict], competency_name: str) -> str:
        """Format competency analysis using individual candidate characteristics"""
        if not candidates_with_competencies:
            return "Aday bilgileri bulunamadı."
        
        # Extract competency scores for each candidate
        candidate_scores = []
        for item in candidates_with_competencies:
            candidate = item["candidate"]
            characteristics = item["characteristics"]
            
            # Find specific competency score
            competency_score = 0.0
            found = False
            
            if "data" in characteristics and "meetingInvitationCharacteristicFeatureItemList" in characteristics["data"]:
                for feature in characteristics["data"]["meetingInvitationCharacteristicFeatureItemList"]:
                    if feature["name"].lower() == competency_name.lower():
                        score_data = feature["score"]
                        if isinstance(score_data, dict):
                            competency_score = float(score_data.get("parsedValue", 0))
                        else:
                            competency_score = float(score_data) if score_data else 0.0
                        found = True
                        break
            
            if found:
                candidate_scores.append({
                    "candidate": candidate,
                    "score": competency_score
                })
        
        if not candidate_scores:
            return f"{competency_name} yetkinliği için skorlar bulunamadı."
        
        # Sort by score (highest first)
        candidate_scores.sort(key=lambda x: x["score"], reverse=True)
        
        # Format response
        response = f"{competency_name} yetkinliği analiz sonuçları:\n\n"
        
        # Find top candidates
        top_score = candidate_scores[0]["score"]
        top_candidates = [c for c in candidate_scores if c["score"] == top_score]
        
        if len(top_candidates) == 1:
            top_candidate = top_candidates[0]["candidate"]
            name = f"{top_candidate.get('name', 'Bilinmeyen')} {top_candidate.get('surname', '')}".strip()
            candidate_id = top_candidate.get('id', '')
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            response += f"Bu adaylar arasında {competency_name} yetkinliğinde en yüksek puanı alan aday [**{name}**]({admin_url}) olup, {top_score} puan almıştır.\n\n"
        else:
            top_names_with_links = []
            for item in top_candidates:
                candidate = item["candidate"]
                name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
                candidate_id = candidate.get('id', '')
                admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
                top_names_with_links.append(f"[**{name}**]({admin_url})")
            
            response += f"Bu adaylar arasında {competency_name} yetkinliğinde en yüksek puanı alan adaylar {' ve '.join(top_names_with_links)} olup, her ikisi de {top_score} puan almışlardır.\n\n"
        
        response += f"Adayların {competency_name} puanlarının sıralaması:\n"
        for i, item in enumerate(candidate_scores, 1):
            candidate = item["candidate"]
            score = item["score"]
            name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
            candidate_id = candidate.get('id', '')
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            response += f"{i}. [**{name}**]({admin_url}) - {score} puan\n"
        
        response += f"\nBu sonuçlar, en yüksek puanlı adayların {competency_name.lower()} yetkinliğinde diğer adaylara göre daha güçlü olduklarını göstermektedir.\n\n"
        response += "Detaylı analiz için aday isimlerine tıklayabilirsiniz."
        
        return response
    
    def _analyze_query_intent(self, message: str, context: ConversationContext) -> Dict[str, Any]:
        """Sorgu niyetini analiz et ve uygun fonksiyonları belirle"""
        message_lower = message.lower()
        
        # 1. KARMAŞIK SORGULAR - ÖNCELİKLİ
        # Hem yetkinlik hem de soru-cevap isteyen karmaşık sorgular
        if (any(keyword in message_lower for keyword in ["müşteri odaklılık", "iletişim", "analitik", "yetkinlik", "beceri", "liderlik", "problem çözme", "planlama"]) and
            ("soru" in message_lower or "cevap" in message_lower or "hangi soru" in message_lower)):
            return {
                "intent": "mixed_competency_qa",
                "limit": 10,
                "needs_characteristics": True,
                "needs_qa": True,
                "competency": get_competency_from_query(message),
                "reason": "Kullanıcı belirli yetkinlikteki soru-cevap performansını istiyor"
            }
        
        # 2. YETKİNLİK KARŞILAŞTIRMA - ÖNCELİKLİ (sayısal limit kontrolünden önce)
        # Hem yetkinlik kelimesi hem de sayısal limit varsa yetkinlik karşılaştırma olarak algıla
        has_competency_keyword = any(keyword in message_lower for keyword in ["müşteri odaklılık", "iletişim", "analitik", "yetkinlik", "beceri", "liderlik", "problem çözme", "planlama"])
        has_ranking_keyword = "en yüksek" in message_lower or "en iyi" in message_lower or "ilk" in message_lower
        has_number = re.findall(r'\d+', message)
        
        if has_competency_keyword and (has_ranking_keyword or has_number):
            limit = 10
            if has_number:
                limit = min(int(has_number[0]), 20)
            return {
                "intent": "competency_comparison",
                "limit": limit,
                "needs_characteristics": True,
                "competency": get_competency_from_query(message),
                "reason": f"Kullanıcı belirli yetkinlikte en iyi {limit} adayı bulmak istiyor"
            }
        
        # 3. SAYISAL LİMİT İÇEREN ÇOKLU ADAY SORGULARI
        numbers = re.findall(r'\d+', message)
        if numbers and any(keyword in message_lower for keyword in ["aday", "kişi", "insan"]):
            limit = min(int(numbers[0]), 20)  # max 20 aday
            return {
                "intent": "top_candidates_list",
                "limit": limit,
                "needs_characteristics": False,
                "reason": f"Kullanıcı {limit} aday listesi istiyor"
            }
        
        # 4. YETKİNLİK KARŞILAŞTIRMA - "KİM/HANGİSİ" VARSA
        if (any(keyword in message_lower for keyword in ["müşteri odaklılık", "iletişim", "analitik", "yetkinlik", "beceri", "liderlik", "problem çözme", "planlama"]) and
            ("kim" in message_lower or "hangisi" in message_lower or "en yüksek" in message_lower)):
            return {
                "intent": "competency_comparison",
                "limit": 10,
                "needs_characteristics": True,
                "competency": get_competency_from_query(message),
                "reason": "Kullanıcı belirli yetkinlikte en iyi adayı bulmak istiyor"
            }
        
        # 4. TEK ADAY + SORU-CEVAP (Q&A)
        if (("en yüksek" in message_lower or "en başarılı" in message_lower or "en iyi" in message_lower) and
            ("soru" in message_lower or "cevap" in message_lower or "hangi soru" in message_lower)):
            return {
                "intent": "single_candidate_with_qa",
                "limit": 1,
                "needs_qa": True,
                "reason": "Kullanıcı en başarılı adayın soru-cevap detaylarını istiyor"
            }
        
        # 5. CONTEXT REFERANSLI SORGULAR
        if any(keyword in message_lower for keyword in ["bu adaylar", "bunlar", "onların", "bu kişiler", "bu adayların"]) and context.current_candidates:
            # Eğer yetkinlik kelimesi varsa yetkinlik analizi, değilse QA analizi
            if any(keyword in message_lower for keyword in ["müşteri odaklılık", "iletişim", "analitik", "yetkinlik", "beceri"]):
                return {
                    "intent": "context_candidates_analysis",
                    "candidate_ids": context.current_candidates,
                    "needs_characteristics": True,
                    "competency": get_competency_from_query(message),
                    "reason": "Kullanıcı context'teki adayların yetkinlik analizi istiyor"
                }
            else:
                return {
                    "intent": "context_qa_analysis",
                    "candidate_ids": context.current_candidates,
                    "needs_qa": True,
                    "reason": "Kullanıcı context'teki adayların soru-cevap detaylarını istiyor"
                }
        
        # 6. KARŞILAŞTIRMALI SORGULAR
        if ("karşılaştır" in message_lower or "kıyasla" in message_lower or "farkı" in message_lower):
            return {
                "intent": "comparative_analysis",
                "limit": 10,
                "needs_characteristics": True,
                "needs_qa": True,
                "competency": get_competency_from_query(message),
                "reason": "Kullanıcı adayları karşılaştırma istiyor"
            }
        
        # 7. EN ZAYIF/EN İYİ CEVAP TESPİTİ
        if ("en zayıf" in message_lower or "en düşük" in message_lower or "en kötü" in message_lower or
            "en iyi" in message_lower and "cevap" in message_lower):
            return {
                "intent": "best_worst_answer_analysis",
                "limit": 1,
                "needs_qa": True,
                "reason": "Kullanıcı en zayıf/en iyi cevabı tespit etmek istiyor"
            }
        
        # 8. TEK ADAY + YETKİNLİK (GENEL)
        if (("en yüksek" in message_lower or "en başarılı" in message_lower or "en iyi" in message_lower) and
           ("aday" in message_lower) and
           not ("soru" in message_lower or "cevap" in message_lower) and
           not any(keyword in message_lower for keyword in ["müşteri odaklılık", "iletişim", "analitik", "yetkinlik", "beceri"])):
            return {
                "intent": "single_candidate_with_details",
                "limit": 1,
                "needs_characteristics": True,
                "reason": "Kullanıcı tek bir aday hakkında detaylı bilgi istiyor"
            }
        
        # ÇOKLU ADAY LİSTESİ - SAYISAL BELİRTİM VARSA
        numbers = re.findall(r'\d+', message)
        if numbers and any(keyword in message_lower for keyword in ["aday", "kişi", "insan"]):
            limit = min(int(numbers[0]), 20)  # max 20 aday
            return {
                "intent": "top_candidates_list",
                "limit": limit,
                "needs_characteristics": False,
                "reason": f"Kullanıcı {limit} aday listesi istiyor"
            }
        
        # YETKİNLİK KARŞILAŞTIRMA - "KİM" veya "HANGİSİ" VARSA
        if (any(keyword in message_lower for keyword in ["müşteri odaklılık", "iletişim", "analitik", "yetkinlik", "beceri"]) and
            ("kim" in message_lower or "hangisi" in message_lower or "en yüksek" in message_lower)):
            return {
                "intent": "competency_comparison",
                "limit": 10,
                "needs_characteristics": True,
                "competency": get_competency_from_query(message),
                "reason": "Kullanıcı belirli yetkinlikte en iyi adayı bulmak istiyor"
            }
        
        # SORU-CEVAP (Q&A) ANALİZİ
        if any(keyword in message_lower for keyword in ["sorulara", "cevaplar", "mülakat", "hangi soru", "nasıl cevap", "cevap vermiş"]):
            if context.current_candidates:
                return {
                    "intent": "context_qa_analysis",
                    "candidate_ids": context.current_candidates,
                    "needs_qa": True,
                    "reason": "Kullanıcı context'teki adayların soru-cevap detaylarını istiyor"
                }
            else:
                return {
                    "intent": "top_candidates_with_qa",
                    "limit": 5,
                    "needs_qa": True,
                    "reason": "Kullanıcı adayların soru-cevap detaylarını istiyor"
                }
        
        # DETAY/ÖZET SORGULARI
        if any(keyword in message_lower for keyword in ["hakkında", "özeti", "detayları", "bilgileri", "skorları", "analizi"]):
            if context.current_candidate_id:
                return {
                    "intent": "candidate_details",
                    "candidate_id": context.current_candidate_id,
                    "needs_characteristics": True,
                    "reason": "Kullanıcı mevcut aday hakkında detay istiyor"
                }
            else:
                return {
                    "intent": "single_candidate_with_details",
                    "limit": 1,
                    "needs_characteristics": True,
                    "reason": "Kullanıcı aday hakkında detay istiyor, önce en yüksek puanlı adayı bul"
                }
        
        # Context referansı
        if any(keyword in message_lower for keyword in ["bu adaylar", "bunlar", "onların", "bu kişiler"]) and context.current_candidates:
            return {
                "intent": "context_candidates_analysis",
                "candidate_ids": context.current_candidates,
                "needs_characteristics": True,
                "competency": get_competency_from_query(message),
                "reason": "Kullanıcı context'teki adaylar hakkında soru soruyor"
            }
        
        # Default: genel aday listesi
        return {
            "intent": "general_candidates_list",
            "limit": 5,
            "needs_characteristics": False,
            "reason": "Genel aday sorgusu"
        }
    
    def _format_single_candidate_with_details(self, candidate: Dict, characteristics: Dict) -> str:
        """Tek aday için detaylı formatlama"""
        name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
        candidate_id = candidate.get('id', '')
        admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
        
        response = f"## Görüşmedeki En Yüksek Puanlı Aday\n\n"
        response += f"**[**{name}**]({admin_url})** - {candidate.get('avarageScore', 0):.2f} puan\n\n"
        
        response += "### 📊 Genel Skorlar\n"
        response += f"- 📈 Genel Ortalama: {candidate.get('avarageScore', 0):.2f}\n"
        response += f"- 🎯 Karakteristik Skor: {candidate.get('characteristicFeatureScore', 0):.2f}\n"
        response += f"- 📋 Kriter Skor: {candidate.get('criterionScore', 0):.2f}\n\n"
        
        # Yetkinlik skorlarını ekle
        if characteristics and "data" in characteristics and "meetingInvitationCharacteristicFeatureItemList" in characteristics["data"]:
            response += "### 🎯 Yetkinlik Skorları\n"
            for feature in characteristics["data"]["meetingInvitationCharacteristicFeatureItemList"]:
                feature_name = feature.get("name", "Bilinmeyen")
                score_data = feature.get("score", 0)
                if isinstance(score_data, dict):
                    score = score_data.get("parsedValue", 0)
                else:
                    score = float(score_data) if score_data else 0.0
                
                response += f"- **{feature_name}**: {score:.2f} puan\n"
        
        response += f"\n📧 **Email**: {candidate.get('email', 'N/A')}\n"
        response += f"📝 **Durum**: {candidate.get('statusText', 'N/A')}\n\n"
        
        response += f"Detaylı analiz için [**adaya özel linke**]({admin_url}) tıklayabilirsiniz."
        
        return response
    
    def _format_candidate_with_qa(self, candidate: Dict, qa_details: Dict) -> str:
        """Tek aday için soru-cevap formatlama"""
        name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
        candidate_id = candidate.get('id', '')
        admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
        
        response = f"## Görüşmedeki En Başarılı Aday\n\n"
        response += f"**[**{name}**]({admin_url})** - {candidate.get('avarageScore', 0):.2f} puan\n\n"
        
        response += "### 📋 Mülakat Soruları ve Cevapları\n"
        
        if qa_details and "meetingRecordItemList" in qa_details:
            for item in qa_details["meetingRecordItemList"]:
                question = item.get("meetingQuestionTitle", "Soru başlığı yok")
                answer = item.get("givenAnswer", "Cevap verilmemiş")
                score = item.get("score", 0)
                analysis = item.get("scoreAnalysisReason", "Analiz yok")
                
                response += f"\n**📝 Soru**: {question}\n"
                response += f"**💬 Cevap**: {answer}\n"
                response += f"**⭐ Puan**: {score}\n"
                response += f"**🔍 Analiz**: {analysis}\n"
                response += "---\n"
        
        response += f"\nDetaylı analiz için [**adaya özel linke**]({admin_url}) tıklayabilirsiniz."
        
        return response
    
    def _format_multiple_candidates_with_qa(self, candidates_with_qa: List[Dict]) -> str:
        """Çoklu aday için soru-cevap formatlama"""
        if not candidates_with_qa:
            return "Aday bilgileri bulunamadı."
        
        response = "## Adayların Mülakat Soruları ve Cevapları\n\n"
        
        for i, item in enumerate(candidates_with_qa, 1):
            candidate = item["candidate"]
            qa_details = item["qa_details"]
            name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
            candidate_id = candidate.get('id', '')
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            score = candidate.get('avarageScore', 0)
            
            response += f"### {i}. [**{name}**]({admin_url}) - {score:.2f} puan\n\n"
            
            if qa_details and "meetingRecordItemList" in qa_details:
                for j, qa_item in enumerate(qa_details["meetingRecordItemList"][:3], 1):  # İlk 3 soru
                    question = qa_item.get("meetingQuestionTitle", "Soru başlığı yok")
                    answer = qa_item.get("givenAnswer", "Cevap verilmemiş")
                    item_score = qa_item.get("score", 0)
                    
                    response += f"**Soru {j}**: {question}\n"
                    response += f"**Cevap**: {answer}\n"
                    response += f"**Puan**: {item_score}\n\n"
            
            response += "---\n\n"
        
        return response
    
    def _filter_qa_by_competency(self, qa_details: Dict, competency_name: str) -> Dict:
        """Soru-cevap detaylarını belirli yetkinliğe göre filtrele"""
        if not qa_details or "meetingRecordItemList" not in qa_details:
            return qa_details
        
        filtered_items = []
        for item in qa_details["meetingRecordItemList"]:
            question_title = item.get("meetingQuestionTitle", "").lower()
            question_desc = item.get("meetingQuestionDescription", "").lower()
            
            # Yetkinlik kelimesi soru başlığında veya açıklamasında geçiyorsa
            if (competency_name.lower() in question_title or
                competency_name.lower() in question_desc):
                filtered_items.append(item)
        
        return {
            "meetingInvitationId": qa_details.get("meetingInvitationId"),
            "totalScore": qa_details.get("totalScore"),
            "meetingRecordItemList": filtered_items
        }
    
    def _format_competency_qa_analysis(self, candidates_with_qa: List[Dict], competency_name: str) -> str:
        """Belirli yetkinliğe göre soru-cevap analizi formatla"""
        if not candidates_with_qa:
            return f"{competency_name} yetkinliği için analiz yapılamadı."
        
        response = f"## {competency_name} Yetkinliği Soru-Cevap Analizi\n\n"
        
        # Her aday için yetkinlikle ilgili soruları ve puanlarını göster
        for i, item in enumerate(candidates_with_qa, 1):
            candidate = item["candidate"]
            qa_details = item["qa_details"]
            name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
            candidate_id = candidate.get('id', '')
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            score = candidate.get('avarageScore', 0)
            
            response += f"### {i}. [**{name}**]({admin_url}) - {score:.2f} puan\n\n"
            
            if qa_details and "meetingRecordItemList" in qa_details:
                response += f"**{competency_name} ile ilgili sorular ve cevapları:**\n"
                
                for j, qa_item in enumerate(qa_details["meetingRecordItemList"], 1):
                    question = qa_item.get("meetingQuestionTitle", "Soru başlığı yok")
                    answer = qa_item.get("givenAnswer", "Cevap verilmemiş")
                    item_score = qa_item.get("score", 0)
                    analysis = qa_item.get("scoreAnalysisReason", "Analiz yok")
                    
                    response += f"**Soru {j}**: {question}\n"
                    response += f"**Cevap**: {answer}\n"
                    response += f"**Puan**: {item_score}\n"
                    response += f"**Analiz**: {analysis}\n"
                    response += "---\n"
            
            response += "\n"
        
        return response
    
    def _format_comparative_analysis(self, first_candidate: Dict, first_qa: Dict, other_candidates: List[Dict], competency_name: str) -> str:
        """Karşılaştırmalı analiz formatla"""
        first_name = f"{first_candidate.get('name', 'Bilinmeyen')} {first_candidate.get('surname', '')}".strip()
        first_id = first_candidate.get('id', '')
        first_admin_url = f"https://admin.meetgate.ai/analyse/result/{first_id}"
        first_score = first_candidate.get('avarageScore', 0)
        
        response = f"## Karşılaştırmalı Analiz: {competency_name}\n\n"
        response += f"**Birinci Aday**: [**{first_name}**]({first_admin_url}) - {first_score:.2f} puan\n\n"
        
        response += f"### Birinci Adayın {competency_name} Soruları:\n"
        if first_qa and "meetingRecordItemList" in first_qa:
            for i, item in enumerate(first_qa["meetingRecordItemList"][:3], 1):
                question = item.get("meetingQuestionTitle", "Soru başlığı yok")
                answer = item.get("givenAnswer", "Cevap verilmemiş")
                score = item.get("score", 0)
                response += f"**Soru {i}**: {question}\n"
                response += f"**Cevap**: {answer}\n"
                response += f"**Puan**: {score}\n"
                response += "---\n"
        
        response += f"\n### Diğer Adayların {competency_name} Skorları:\n"
        for i, candidate_data in enumerate(other_candidates[:3], 1):
            candidate = candidate_data["candidate"]
            characteristics = candidate_data["characteristics"]
            name = f"{candidate.get('name', 'Bilinmeyen')} {candidate.get('surname', '')}".strip()
            candidate_id = candidate.get('id', '')
            admin_url = f"https://admin.meetgate.ai/analyse/result/{candidate_id}"
            score = candidate.get('avarageScore', 0)
            
            # Yetkinlik skorunu bul
            competency_score = 0.0
            if characteristics and "data" in characteristics and "meetingInvitationCharacteristicFeatureItemList" in characteristics["data"]:
                for feature in characteristics["data"]["meetingInvitationCharacteristicFeatureItemList"]:
                    if feature["name"].lower() == competency_name.lower():
                        score_data = feature.get("score", 0)
                        if isinstance(score_data, dict):
                            competency_score = float(score_data.get("parsedValue", 0))
                        else:
                            competency_score = float(score_data) if score_data else 0.0
                        break
            
            response += f"{i}. [**{name}**]({admin_url}) - {score:.2f} puan (Yetkinlik: {competency_score:.2f})\n"
        
        return response
    
    async def chat(
        self,
        meeting_id: str,
        message: str,
        conversation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Ana chat fonksiyonu"""
        
        # Get or create context
        if conversation_id:
            context = self.context_manager.get_context(conversation_id)
            if not context:
                context = self.context_manager.create_context(meeting_id)
        else:
            context = self.context_manager.create_context(meeting_id)
        
        # Sorgu niyetini analiz et
        query_intent = self._analyze_query_intent(message, context)
        
        try:
            function_results = []
            assistant_response = ""
            
            if query_intent["intent"] == "single_candidate_with_details":
                # En yüksek puanlı tek adayı getir ve detaylarını göster
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": 1, "sort_by": "avarageScore"},
                    context
                )
                function_results.append(candidates_result)
                
                if candidates_result["result"]:
                    candidate = candidates_result["result"][0]
                    characteristics_result = await self._execute_function(
                        "get_candidate_characteristics",
                        {"candidate_id": candidate["id"]},
                        context
                    )
                    function_results.append(characteristics_result)
                    
                    assistant_response = self._format_single_candidate_with_details(
                        candidate,
                        characteristics_result["result"]
                    )
            
            elif query_intent["intent"] == "single_candidate_with_qa":
                # En yüksek puanlı tek adayı getir ve soru-cevap detaylarını göster
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": 1, "sort_by": "avarageScore"},
                    context
                )
                function_results.append(candidates_result)
                
                if candidates_result["result"]:
                    candidate = candidates_result["result"][0]
                    qa_result = await self._execute_function(
                        "get_candidate_detail",
                        {"candidate_id": candidate["id"]},
                        context
                    )
                    function_results.append(qa_result)
                    
                    assistant_response = self._format_candidate_with_qa(
                        candidate,
                        qa_result["result"]
                    )
                
            elif query_intent["intent"] == "top_candidates_list":
                # En yüksek puanlı aday listesi
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": query_intent["limit"], "sort_by": "avarageScore"},
                    context
                )
                function_results.append(candidates_result)
                
                assistant_response = self._format_candidates_with_links(candidates_result["result"])
            
            elif query_intent["intent"] == "top_candidates_with_qa":
                # En yüksek puanlı adayları getir ve soru-cevap detaylarını göster
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": query_intent["limit"], "sort_by": "avarageScore"},
                    context
                )
                function_results.append(candidates_result)
                
                if candidates_result["result"]:
                    # Her aday için QA detaylarını getir
                    candidates_with_qa = []
                    for candidate in candidates_result["result"]:
                        qa_result = await self._execute_function(
                            "get_candidate_detail",
                            {"candidate_id": candidate["id"]},
                            context
                        )
                        candidates_with_qa.append({
                            "candidate": candidate,
                            "qa_details": qa_result["result"]
                        })
                    
                    assistant_response = self._format_multiple_candidates_with_qa(candidates_with_qa)
            
            elif query_intent["intent"] == "context_qa_analysis":
                # Context'teki adayların soru-cevap detaylarını analiz et
                candidates_with_qa = []
                for candidate_id in query_intent["candidate_ids"]:
                    # Aday bilgilerini getir
                    candidates_result = await self._execute_function(
                        "get_top_candidates",
                        {"limit": 50, "sort_by": "avarageScore"},
                        context
                    )
                    
                    candidate = None
                    for c in candidates_result["result"]:
                        if c["id"] == candidate_id:
                            candidate = c
                            break
                    
                    if candidate:
                        qa_result = await self._execute_function(
                            "get_candidate_detail",
                            {"candidate_id": candidate_id},
                            context
                        )
                        candidates_with_qa.append({
                            "candidate": candidate,
                            "qa_details": qa_result["result"]
                        })
                
                assistant_response = self._format_multiple_candidates_with_qa(candidates_with_qa)
                
            elif query_intent["intent"] == "candidate_details":
                # Mevcut adayın detayları
                characteristics_result = await self._execute_function(
                    "get_candidate_characteristics",
                    {"candidate_id": query_intent["candidate_id"]},
                    context
                )
                function_results.append(characteristics_result)
                
                # Aday bilgilerini getir
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": 50, "sort_by": "avarageScore"},
                    context
                )
                
                candidate = None
                for c in candidates_result["result"]:
                    if c["id"] == query_intent["candidate_id"]:
                        candidate = c
                        break
                
                if candidate:
                    assistant_response = self._format_single_candidate_with_details(
                        candidate, 
                        characteristics_result["result"]
                    )
                
            elif query_intent["intent"] == "competency_comparison":
                # Yetkinlik karşılaştırma
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": query_intent["limit"], "sort_by": "avarageScore"},
                    context
                )
                function_results.append(candidates_result)
                
                competency_name = query_intent.get("competency") or "Müşteri Odaklılık"
                print(f"DEBUG: competency_name from query_intent: {competency_name}")
                
                # Get characteristics for each candidate
                candidates_with_competencies = []
                for candidate in candidates_result["result"]:
                    characteristics = await self._execute_function(
                        "get_candidate_characteristics",
                        {"candidate_id": candidate["id"]},
                        context
                    )
                    candidates_with_competencies.append({
                        "candidate": candidate,
                        "characteristics": characteristics["result"]
                    })
                
                assistant_response = self._format_competency_analysis_new(
                    candidates_with_competencies,
                    competency_name
                )
                
            elif query_intent["intent"] == "context_candidates_analysis":
                # Context'teki adayları analiz et
                candidates_with_competencies = []
                for candidate_id in query_intent["candidate_ids"]:
                    # Aday bilgilerini getir
                    candidates_result = await self._execute_function(
                        "get_top_candidates",
                        {"limit": 50, "sort_by": "avarageScore"},
                        context
                    )
                    
                    candidate = None
                    for c in candidates_result["result"]:
                        if c["id"] == candidate_id:
                            candidate = c
                            break
                    
                    if candidate:
                        characteristics = await self._execute_function(
                            "get_candidate_characteristics",
                            {"candidate_id": candidate_id},
                            context
                        )
                        candidates_with_competencies.append({
                            "candidate": candidate,
                            "characteristics": characteristics["result"]
                        })
                
                competency_name = query_intent["competency"] or "Müşteri Odaklılık"
                assistant_response = self._format_competency_analysis_new(
                    candidates_with_competencies,
                    competency_name
                )
                
            else:  # general_candidates_list
                # Genel aday listesi
                candidates_result = await self._execute_function(
                    "get_top_candidates",
                    {"limit": query_intent["limit"], "sort_by": "avarageScore"},
                    context
                )
                function_results.append(candidates_result)
                
                assistant_response = self._format_candidates_with_links(candidates_result["result"])
        
        except Exception as e:
            print(f"Error in chat function: {e}")
            assistant_response = "Üzgünüm, yanıt oluştururken bir hata oluştu. Lütfen tekrar deneyin."
        
        # Update history
        self.context_manager.add_to_history(
            conversation_id=context.conversation_id,
            user_message=message,
            assistant_response=assistant_response
        )
        
        return {
            "response": assistant_response,
            "conversation_id": context.conversation_id,
            "metadata": {
                "function_calls": len(function_results),
                "context_used": context.current_candidates is not None,
                "query_intent": query_intent["intent"],
                "reason": query_intent["reason"]
            }
        }
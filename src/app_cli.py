from src.agents.lead import LeadAgent
from loguru import logger

lead_agent = LeadAgent()

def run():
    print(
        "Mentor Bahasa Inggris Virtual \n"
        "Coba tulis pesan: \n"
        "- Buatkan soal reading \n"
        "- Periksa: I goes to school \n"
        "- Berikan saya tips belajar \n"
        "atau ngobrol bebas"
    )

    while True:
        prompt = input("[User]: ")

        if prompt.lower() == "/exit":
            break

        response = lead_agent.handle_send_message(
            user_id=101010,
            message_text=prompt,
        )

        logger.success(f"[AI]: {response["text"]}")
        

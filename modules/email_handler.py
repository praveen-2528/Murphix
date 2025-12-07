"""
Ollama Latency Test - Measures time to first token
"""
import ollama
import time

MODEL = "gemma3:latest"

def test_latency():
    """Interactive chat to test streaming latency"""
    print("\n" + "="*50)
    print("🧪 OLLAMA LATENCY TEST")
    print("="*50)
    print(f"Model: {MODEL}")
    print("Type your question and press Enter")
    print("Type 'quit' to exit\n")
    
    while True:
        try:
            user_input = input("\n📝 You: ").strip()
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break
            
            if not user_input:
                continue
            
            # Start timing
            start_time = time.time()
            first_token_time = None
            full_response = ""
            token_count = 0
            
            print("\n🤖 AI: ", end="", flush=True)
            
            # Stream response
            stream = ollama.chat(
                model=MODEL,
                messages=[{"role": "user", "content": user_input}],
                stream=True
            )
            
            for chunk in stream:
                content = chunk.get("message", {}).get("content", "")
                if content:
                    # Record first token time
                    if first_token_time is None:
                        first_token_time = time.time()
                        latency = first_token_time - start_time
                        print(f"[⚡{latency:.2f}s] ", end="", flush=True)
                    
                    print(content, end="", flush=True)
                    full_response += content
                    token_count += 1
            
            # Final timing
            end_time = time.time()
            total_time = end_time - start_time
            generation_time = end_time - (first_token_time or start_time)
            
            print("\n")
            print("-" * 40)
            print(f"⏱️  Time to first token: {latency:.3f}s")
            print(f"⏱️  Generation time:     {generation_time:.3f}s")
            print(f"⏱️  Total time:          {total_time:.3f}s")
            print(f"📊 Tokens generated:    {token_count}")
            print(f"📊 Tokens/second:       {token_count/generation_time:.1f}" if generation_time > 0 else "")
            print("-" * 40)
            
        except KeyboardInterrupt:
            print("\n\nInterrupted!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")


if __name__ == "__main__":
    test_latency()

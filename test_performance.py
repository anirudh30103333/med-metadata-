import os
import time
from inference_pipeline import extract_metadata

def test_performance():
    print("Running §5.5 Performance Benchmarks...")
    
    reports_dir = "sample_reports"
    reports = [f for f in os.listdir(reports_dir) if f.endswith(".txt")]
    # Limit to 10 for consistency
    reports = reports[:10]
    
    total_time = 0
    
    for report_txt in reports:
        with open(os.path.join(reports_dir, report_txt), "r", encoding="utf-8") as f:
            text = f.read()
            
        start = time.perf_counter()
        extract_metadata(text, use_llm=False)
        end = time.perf_counter()
        
        total_time += (end - start)
        
    avg_latency_ms = (total_time / len(reports)) * 1000
    throughput_per_min = 60 / (total_time / len(reports))
    
    print("\n--- Performance Benchmarks (Heuristic Mode) ---")
    print(f"Average Latency : {avg_latency_ms:.2f} ms per report")
    print(f"Throughput      : {throughput_per_min:.2f} reports per minute")
    print("-----------------------------------------------\n")

if __name__ == "__main__":
    test_performance()

def main():
    """Measure load latency, peak worker RSS, RAM headroom, swap growth and tokens/s."""
    import json,threading,time
    from pathlib import Path
    from rusa_ai.local_model import LocalGGUFModel, MIB, available_memory_bytes

    def proc_rss(pid):
        try:
            for line in Path(f'/proc/{pid}/status').read_text().splitlines():
                if line.startswith('VmRSS:'): return int(line.split()[1])/1024
        except OSError: pass
        return 0.0

    def meminfo():
        d={}
        for line in Path('/proc/meminfo').read_text().splitlines():
            if ':' in line:
                k,v=line.split(':',1)
                if k in ('SwapFree','SwapTotal'): d[k]=int(v.strip().split()[0])*1024
        return d

    model=LocalGGUFModel(); before=available_memory_bytes(); swap_before=meminfo()
    stop=threading.Event(); samples=[]
    def sampler():
        while not stop.is_set() and model._proc:
            samples.append({'worker_rss_mb':proc_rss(model._proc.pid),
                            'available_ram_mb':available_memory_bytes()/MIB,
                            'swap_free_mb':meminfo().get('SwapFree',0)/MIB})
            stop.wait(.2)
    try:
        info=model.preflight(); after_load=available_memory_bytes()
        thread=threading.Thread(target=sampler,daemon=True); thread.start()
        prompts=['Jelaskan fungsi RAM dalam satu kalimat.','Hitung 17 dikali 19 dan jelaskan singkat.','Buat tiga langkah untuk memeriksa file konfigurasi.']
        runs=[]
        for prompt in prompts:
            t=time.monotonic(); output=model.generate(prompt,max_tokens=96,temperature=0.0)
            runs.append({'wall_seconds':round(time.monotonic()-t,3),'metrics':model.last_metrics,'output_chars':len(output)})
        stop.set(); thread.join(2)
        swap_after=meminfo(); report={'status':'PASS','model':info,'load_seconds':info['load_seconds'],
          'available_ram_before_mb':round(before/MIB),'available_ram_after_load_mb':round(after_load/MIB),
          'worker_rss_peak_mb':round(max((x['worker_rss_mb'] for x in samples),default=0),1),
          'available_ram_min_during_run_mb':round(min((x['available_ram_mb'] for x in samples),default=after_load/MIB)),
          'swap_used_delta_mb':round(((swap_after.get('SwapTotal',0)-swap_after.get('SwapFree',0))-(swap_before.get('SwapTotal',0)-swap_before.get('SwapFree',0)))/MIB,1),
          'samples':len(samples),'runs':runs,
          'stability':'PASS' if len(runs)==3 and model._proc and model._proc.is_alive() else 'FAIL',
          'note':'tokens_per_sec berasal dari usage completion_tokens backend; null jika backend tidak mengembalikan usage.'}
        print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:
        stop.set(); model.close()


if __name__ == '__main__':
    main()

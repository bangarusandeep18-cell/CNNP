import statistics, math, zlib
def stats(a):
    if not a: return {}
    b=sorted(a)
    return {**{f'p{i}':b[math.ceil(i*len(b)/100)-1] for i in (50,95,99)},
            'jitter':round(statistics.mean(abs(x-y) for x,y in zip(a,a[1:])),3) if len(a)>1 else None}
def transport():
    waiting={}; result=b''; trace=[]
    for seq,data in [(3,b'DEF'),(3,b'DEF'),(0,b'ABC'),(6,b'G')]:
        if seq>=len(result): waiting[seq]=data
        while len(result) in waiting: result+=waiting.pop(len(result))
        trace.append([seq,len(result)])
    srtt=var=None
    timers=[]
    for t in (90,120,102,130):
        if srtt is None: srtt,var=t,t/2
        else: var,srtt=.75*var+.25*abs(srtt-t),.875*srtt+.125*t
        timers.append(round(srtt+4*var,2))
    cwnd,limit,dup=1,4,0
    curve=[]
    for event in ['ack']*5+['duplicate']*4+['ack','ack','timeout']:
        phase=event
        if event=='duplicate':
            dup+=1
            if dup==3:
                limit=max(2,cwnd/2); cwnd=limit+3; phase='fast retransmit'
            elif dup>3: cwnd+=1; phase='fast recovery'
        elif event=='timeout':
            limit=max(2,cwnd/2); cwnd=1; dup=0
        else:
            if dup>=3: cwnd=limit; phase='exit recovery'
            elif cwnd<limit: cwnd+=1; phase='slow start'
            else: cwnd+=1/cwnd; phase='additive increase'
            dup=0
        curve.append([phase,round(cwnd,3)])
    return dict(payload=result.decode(),seq_next=trace,raw_RTO_ms=timers,cwnd_MSS=curve)
def theory(bw,snr,levels,power,gain,loss,delay,jitter):
    one_way=delay+3*jitter
    R=max(0,93.2-.024*one_way-.11*max(0,one_way-177.3))
    return dict(Shannon_bps=bw*math.log2(1+10**(snr/10)),Nyquist_bps=2*bw*math.log2(levels),
                received_dBm=power+gain-loss,CRC32=hex(zlib.crc32(b'123456789')),flipped=hex(zlib.crc32(b'023456789')),
                illustrative_buffer_ms=3*jitter,budget_ms=one_way,delay_only_R=R,
                example_PTP_offset_ns=((140-100)-(260-230))/2)

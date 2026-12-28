
/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64:	file format elf64-x86-64

Disassembly of section .text:

0000000000401000 <.text>:
  48b6e0:      	cmp	rsp, qword ptr [r14 + 0x10]
  48b6e4:      	jbe	0x48b758
  48b6e6:      	push	rbp
  48b6e7:      	mov	rbp, rsp
  48b6ea:      	sub	rsp, 0x38
  48b6ee:      	mov	r8, qword ptr [rip + 0xb95f3] # 0x544ce8
  48b6f5:      	cmp	r8, 0x1
  48b6f9:      	jb	0x48b74b
  48b6fb:      	mov	rbx, qword ptr [rip + 0xb936e] # 0x544a70
  48b702:      	mov	rdi, qword ptr [rip + 0xb936f] # 0x544a78
  48b709:      	dec	r8
  48b70c:      	mov	rdx, qword ptr [rip + 0xb95cd] # 0x544ce0
  48b713:      	mov	r9, qword ptr [rip + 0xb95d6] # 0x544cf0
  48b71a:      	dec	r9
  48b71d:      	mov	r10, r9
  48b720:      	neg	r10
  48b723:      	sar	r10, 0x3f
  48b727:      	and	r10d, 0x10
  48b72b:      	lea	rsi, [rdx + r10]
  48b72f:      	lea	rax, [rip + 0x3fea2]    # 0x4cb5d8
  48b736:      	mov	rcx, rax
  48b739:      	call	0x48b760  ; main.run
  48b73e:      	nop
  48b740:      	call	0x47dbe0  ; os.Exit
  48b745:      	add	rsp, 0x38
  48b749:      	pop	rbp
  48b74a:      	ret
  48b74b:      	mov	eax, 0x1
  48b750:      	xor	ecx, ecx
  48b752:      	call	0x463700  ; runtime.panicSliceB
  48b757:      	nop
  48b758:      	call	0x461520  ; runtime.morestack_noctxt
  48b75d:      	jmp	0x48b6e0
  48b75f:      	int3

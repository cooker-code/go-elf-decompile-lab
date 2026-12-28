
/Users/blank/wangliang/gitcode/go-elf-decompile-lab/samples/hello-cli_v0.1.2_linux_amd64:	file format elf64-x86-64

Disassembly of section .text:

0000000000401000 <.text>:
  48b760:      	cmp	rsp, qword ptr [r14 + 0x10]
  48b764:      	jbe	0x48ba3f
  48b76a:      	push	rbp
  48b76b:      	mov	rbp, rsp
  48b76e:      	sub	rsp, 0x58
  48b772:      	mov	qword ptr [rsp + 0x88], rsi
  48b77a:      	mov	qword ptr [rsp + 0x80], rdi
  48b782:      	mov	qword ptr [rsp + 0x78], rcx
  48b787:      	mov	qword ptr [rsp + 0x70], rbx
  48b78c:      	mov	qword ptr [rsp + 0x68], rax
  48b791:      	mov	qword ptr [rsp + 0x98], r9
  48b799:      	mov	qword ptr [rsp + 0x90], r8
  48b7a1:      	nop
  48b7a2:      	lea	rax, [rip + 0x16fd7]    # 0x4a2780
  48b7a9:      	call	0x40dd60  ; runtime.newobject
  48b7ae:      	mov	qword ptr [rsp + 0x40], rax
  48b7b3:      	mov	qword ptr [rax + 0x10], 0x5
  48b7bb:      	lea	rcx, [rip + 0x1cef9]    # 0x4a86bb
  48b7c2:      	mov	qword ptr [rax + 0x8], rcx
  48b7c6:      	mov	qword ptr [rax + 0x48], 0x0
  48b7ce:      	lea	rax, [rip + 0xed0b]     # 0x49a4e0
  48b7d5:      	call	0x40dd60  ; runtime.newobject
  48b7da:      	lea	rcx, [rip - 0x261]      # 0x48b580
  48b7e1:      	mov	qword ptr [rax], rcx
  48b7e4:      	cmp	dword ptr [rip + 0x119025], 0x0 # 0x5a4810
  48b7eb:      	jne	0x48b7f4
  48b7ed:      	mov	rcx, qword ptr [rsp + 0x40]
  48b7f2:      	jmp	0x48b80c
  48b7f4:      	call	0x4632c0  ; runtime.gcWriteBarrier3
  48b7f9:      	mov	rcx, qword ptr [rsp + 0x40]
  48b7fe:      	mov	qword ptr [r11], rcx
  48b801:      	mov	qword ptr [r11 + 0x8], rax
  48b805:      	mov	rdx, qword ptr [rcx]
  48b808:      	mov	qword ptr [r11 + 0x10], rdx
  48b80c:      	mov	qword ptr [rax + 0x8], rcx
  48b810:      	mov	qword ptr [rcx], rax
  48b813:      	mov	rdx, qword ptr [rip + 0xb4f86] # 0x5407a0
  48b81a:      	mov	rbx, qword ptr [rip + 0xb4f87] # 0x5407a8
  48b821:      	mov	qword ptr [rcx + 0x50], rdx
  48b825:      	cmp	dword ptr [rip + 0x118fe4], 0x0 # 0x5a4810
  48b82c:      	je	0x48b83e
  48b82e:      	call	0x4632a0  ; runtime.gcWriteBarrier2
  48b833:      	mov	qword ptr [r11], rbx
  48b836:      	mov	rdx, qword ptr [rcx + 0x58]
  48b83a:      	mov	qword ptr [r11 + 0x8], rdx
  48b83e:      	mov	qword ptr [rcx + 0x58], rbx
  48b842:      	lea	rax, [rip + 0x8837]     # 0x494080
  48b849:      	call	0x40dd60  ; runtime.newobject
  48b84e:      	mov	qword ptr [rsp + 0x38], rax
  48b853:      	nop
  48b854:      	lea	rbx, [rip + 0x3fefd]    # 0x4cb758
  48b85b:      	mov	rcx, rax
  48b85e:      	lea	rdi, [rip + 0x1d07f]    # 0x4a88e4
  48b865:      	mov	esi, 0x7
  48b86a:      	lea	r8, [rip + 0x1de14]     # 0x4a9685
  48b871:      	mov	r9d, 0xd
  48b877:      	mov	rax, qword ptr [rsp + 0x40]
  48b87c:      	nop	dword ptr [rax]
  48b880:      	call	0x48a440  ; flag.(*FlagSet).Var
  48b885:      	nop
  48b886:      	mov	rcx, qword ptr [rsp + 0x38]
  48b88b:      	mov	byte ptr [rcx], 0x0
  48b88e:      	mov	rax, qword ptr [rsp + 0x40]
  48b893:      	lea	rbx, [rip + 0x3febe]    # 0x4cb758
  48b89a:      	lea	rdi, [rip + 0x1cc97]    # 0x4a8538
  48b8a1:      	mov	esi, 0x1
  48b8a6:      	lea	r8, [rip + 0x1ddd8]     # 0x4a9685
  48b8ad:      	mov	r9d, 0xd
  48b8b3:      	call	0x48a440  ; flag.(*FlagSet).Var
  48b8b8:      	mov	rax, qword ptr [rsp + 0x40]
  48b8bd:      	mov	rbx, qword ptr [rsp + 0x88]
  48b8c5:      	mov	rcx, qword ptr [rsp + 0x90]
  48b8cd:      	mov	rdi, qword ptr [rsp + 0x98]
  48b8d5:      	call	0x48b400  ; flag.(*FlagSet).Parse
  48b8da:      	test	rax, rax
  48b8dd:      	je	0x48b930
  48b8df:      	movups	xmmword ptr [rsp + 0x48], xmm15
  48b8e5:      	je	0x48b8eb
  48b8e7:      	mov	rax, qword ptr [rax + 0x8]
  48b8eb:      	mov	qword ptr [rsp + 0x48], rax
  48b8f0:      	mov	qword ptr [rsp + 0x50], rbx
  48b8f5:      	mov	rax, qword ptr [rsp + 0x78]
  48b8fa:      	mov	rbx, qword ptr [rsp + 0x80]
  48b902:      	lea	rcx, [rip + 0x1d648]    # 0x4a8f51
  48b909:      	mov	edi, 0xa
  48b90e:      	lea	rsi, [rsp + 0x48]
  48b913:      	mov	r8d, 0x1
  48b919:      	mov	r9, r8
  48b91c:      	nop	dword ptr [rax]
  48b920:      	call	0x4809e0  ; fmt.Fprintf
  48b925:      	mov	eax, 0x2
  48b92a:      	add	rsp, 0x58
  48b92e:      	pop	rbp
  48b92f:      	ret
  48b930:      	mov	rdx, qword ptr [rsp + 0x40]
  48b935:      	cmp	qword ptr [rdx + 0x38], 0x0
  48b93a:      	nop	word ptr [rax + rax]
  48b940:      	jne	0x48b9e1
  48b946:      	mov	rdx, qword ptr [rsp + 0x38]
  48b94b:      	cmp	byte ptr [rdx], 0x0
  48b94e:      	je	0x48b99e
  48b950:      	movups	xmmword ptr [rsp + 0x48], xmm15
  48b956:      	mov	rax, qword ptr [rip + 0xb4dc3] # 0x540720
  48b95d:      	mov	rbx, qword ptr [rip + 0xb4dc4] # 0x540728
  48b964:      	call	0x40afe0  ; runtime.convTstring
  48b969:      	lea	rcx, [rip + 0x8310]     # 0x493c80
  48b970:      	mov	qword ptr [rsp + 0x48], rcx
  48b975:      	mov	qword ptr [rsp + 0x50], rax
  48b97a:      	mov	rax, qword ptr [rsp + 0x68]
  48b97f:      	mov	rbx, qword ptr [rsp + 0x70]
  48b984:      	lea	rcx, [rsp + 0x48]
  48b989:      	mov	edi, 0x1
  48b98e:      	mov	rsi, rdi
  48b991:      	call	0x480cc0  ; fmt.Fprintln
  48b996:      	xor	eax, eax
  48b998:      	add	rsp, 0x58
  48b99c:      	pop	rbp
  48b99d:      	ret
  48b99e:      	movups	xmmword ptr [rsp + 0x48], xmm15
  48b9a4:      	lea	rdx, [rip + 0x82d5]     # 0x493c80
  48b9ab:      	mov	qword ptr [rsp + 0x48], rdx
  48b9b0:      	lea	rdx, [rip + 0x3f669]    # 0x4cb020
  48b9b7:      	mov	qword ptr [rsp + 0x50], rdx
  48b9bc:      	mov	rax, qword ptr [rsp + 0x68]
  48b9c1:      	mov	rbx, qword ptr [rsp + 0x70]
  48b9c6:      	lea	rcx, [rsp + 0x48]
  48b9cb:      	mov	edi, 0x1
  48b9d0:      	mov	rsi, rdi
  48b9d3:      	call	0x480cc0  ; fmt.Fprintln
  48b9d8:      	xor	eax, eax
  48b9da:      	add	rsp, 0x58
  48b9de:      	pop	rbp
  48b9df:      	nop
  48b9e0:      	ret
  48b9e1:      	mov	rcx, qword ptr [rdx + 0x30]
  48b9e5:      	mov	rbx, qword ptr [rcx + 0x8]
  48b9e9:      	mov	rax, qword ptr [rcx]
  48b9ec:      	movups	xmmword ptr [rsp + 0x48], xmm15
  48b9f2:      	call	0x40afe0  ; runtime.convTstring
  48b9f7:      	lea	rcx, [rip + 0x8282]     # 0x493c80
  48b9fe:      	mov	qword ptr [rsp + 0x48], rcx
  48ba03:      	mov	qword ptr [rsp + 0x50], rax
  48ba08:      	mov	rax, qword ptr [rsp + 0x78]
  48ba0d:      	mov	rbx, qword ptr [rsp + 0x80]
  48ba15:      	lea	rcx, [rip + 0x214f5]    # 0x4acf11
  48ba1c:      	mov	edi, 0x1f
  48ba21:      	lea	rsi, [rsp + 0x48]
  48ba26:      	mov	r8d, 0x1
  48ba2c:      	mov	r9, r8
  48ba2f:      	call	0x4809e0  ; fmt.Fprintf
  48ba34:      	mov	eax, 0x2
  48ba39:      	add	rsp, 0x58
  48ba3d:      	pop	rbp
  48ba3e:      	ret
  48ba3f:      	mov	qword ptr [rsp + 0x8], rax
  48ba44:      	mov	qword ptr [rsp + 0x10], rbx
  48ba49:      	mov	qword ptr [rsp + 0x18], rcx
  48ba4e:      	mov	qword ptr [rsp + 0x20], rdi
  48ba53:      	mov	qword ptr [rsp + 0x28], rsi
  48ba58:      	mov	qword ptr [rsp + 0x30], r8
  48ba5d:      	mov	qword ptr [rsp + 0x38], r9
  48ba62:      	call	0x461520  ; runtime.morestack_noctxt
  48ba67:      	mov	rax, qword ptr [rsp + 0x8]
  48ba6c:      	mov	rbx, qword ptr [rsp + 0x10]
  48ba71:      	mov	rcx, qword ptr [rsp + 0x18]
  48ba76:      	mov	rdi, qword ptr [rsp + 0x20]
  48ba7b:      	mov	rsi, qword ptr [rsp + 0x28]
  48ba80:      	mov	r8, qword ptr [rsp + 0x30]
  48ba85:      	mov	r9, qword ptr [rsp + 0x38]
  48ba8a:      	jmp	0x48b760

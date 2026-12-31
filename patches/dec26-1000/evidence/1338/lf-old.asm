
/tmp/crlf-proof-bench/bench-v2:     file format elf64-x86-64


Disassembly of section .text:

000000000005d3f0 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>>:
   5d3f0:	push   %rbp
   5d3f1:	push   %r15
   5d3f3:	push   %r14
   5d3f5:	push   %r13
   5d3f7:	push   %r12
   5d3f9:	push   %rbx
   5d3fa:	sub    $0x78,%rsp
   5d3fe:	mov    %rdi,%rbx
   5d401:	cmp    $0x4000,%rdx
   5d408:	jae    5d41f <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x2f>
   5d40a:	movb   $0xff,(%rbx)
   5d40d:	mov    %rbx,%rax
   5d410:	add    $0x78,%rsp
   5d414:	pop    %rbx
   5d415:	pop    %r12
   5d417:	pop    %r13
   5d419:	pop    %r14
   5d41b:	pop    %r15
   5d41d:	pop    %rbp
   5d41e:	ret
   5d41f:	mov    %rdx,%r14
   5d422:	mov    %rsi,%r15
   5d425:	movzwl (%rsi),%ebp
   5d428:	mov    $0x41,%r12d
   5d42e:	cmp    $0x202d,%ebp
   5d434:	je     5d45f <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6f>
   5d436:	cmpb   $0x20,0x1(%r15)
   5d43b:	jne    5d469 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x79>
   5d43d:	movzbl (%r15),%r13d
   5d441:	cmp    $0x2d,%r13
   5d445:	ja     5d469 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x79>
   5d447:	movabs $0x2c0000000000,%rax
   5d451:	bt     %r13,%rax
   5d455:	jae    5d469 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x79>
   5d457:	mov    $0x1,%al
   5d459:	mov    %eax,0x8(%rsp)
   5d45d:	jmp    5d493 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xa3>
   5d45f:	movl   $0x0,0x8(%rsp)
   5d467:	jmp    5d493 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xa3>
   5d469:	lea    0x48(%rsp),%rdi
   5d46e:	mov    %r15,%rsi
   5d471:	mov    %r14,%rdx
   5d474:	call   5adb0 <main::wrapped_list::ordered_item>
   5d479:	cmpq   $0x0,0x50(%rsp)
   5d47f:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d481:	movzbl 0x48(%rsp),%r13d
   5d487:	mov    $0x2,%al
   5d489:	mov    %eax,0x8(%rsp)
   5d48d:	mov    $0x100,%r12d
   5d493:	lea    (%r15,%r14,1),%rax
   5d497:	mov    %r15,%rcx
   5d49a:	jmp    5d4b5 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xc5>
   5d49c:	nopl   0x0(%rax)
   5d4a0:	inc    %rcx
   5d4a3:	cmp    $0xd,%edx
   5d4a6:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d4ac:	cmp    $0x3c,%edx
   5d4af:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d4b5:	cmp    %rax,%rcx
   5d4b8:	je     5d538 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x148>
   5d4ba:	movzbl (%rcx),%edx
   5d4bd:	test   %dl,%dl
   5d4bf:	jns    5d4a0 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xb0>
   5d4c1:	mov    %edx,%esi
   5d4c3:	and    $0x1f,%esi
   5d4c6:	movzbl 0x1(%rcx),%r8d
   5d4cb:	and    $0x3f,%r8d
   5d4cf:	cmp    $0xdf,%dl
   5d4d2:	jbe    5d509 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x119>
   5d4d4:	movzbl 0x2(%rcx),%edi
   5d4d8:	shl    $0x6,%r8d
   5d4dc:	and    $0x3f,%edi
   5d4df:	or     %r8d,%edi
   5d4e2:	cmp    $0xf0,%dl
   5d4e5:	jb     5d51f <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x12f>
   5d4e7:	movzbl 0x3(%rcx),%edx
   5d4eb:	add    $0x4,%rcx
   5d4ef:	and    $0x7,%esi
   5d4f2:	shl    $0x12,%esi
   5d4f5:	shl    $0x6,%edi
   5d4f8:	and    $0x3f,%edx
   5d4fb:	or     %edi,%edx
   5d4fd:	or     %esi,%edx
   5d4ff:	cmp    $0xd,%edx
   5d502:	jne    5d4ac <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xbc>
   5d504:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d509:	add    $0x2,%rcx
   5d50d:	shl    $0x6,%esi
   5d510:	or     %r8d,%esi
   5d513:	mov    %esi,%edx
   5d515:	cmp    $0xd,%edx
   5d518:	jne    5d4ac <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xbc>
   5d51a:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d51f:	add    $0x3,%rcx
   5d523:	shl    $0xc,%esi
   5d526:	or     %esi,%edi
   5d528:	mov    %edi,%edx
   5d52a:	cmp    $0xd,%edx
   5d52d:	jne    5d4ac <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0xbc>
   5d533:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d538:	lea    -0x2cf7f(%rip),%rdi        # 305c0 <anon.c5ba1dc4772efe4f6fd33593b1d269bf.2244.llvm.10995119215567640538+0x18>
   5d53f:	mov    %r15,%rsi
   5d542:	mov    %r14,%rdx
   5d545:	call   5e1c0 <<&str as core::str::pattern::Pattern>::is_contained_in>
   5d54a:	test   %al,%al
   5d54c:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d552:	lea    -0x2cf97(%rip),%rdi        # 305c2 <anon.c5ba1dc4772efe4f6fd33593b1d269bf.2244.llvm.10995119215567640538+0x1a>
   5d559:	mov    %r15,%rsi
   5d55c:	mov    %r14,%rdx
   5d55f:	call   5e1c0 <<&str as core::str::pattern::Pattern>::is_contained_in>
   5d564:	test   %al,%al
   5d566:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d56c:	movzwl %bp,%eax
   5d56f:	cmp    $0x202d,%eax
   5d574:	setne  %al
   5d577:	cmp    $0x8000,%r14
   5d57e:	setb   %cl
   5d581:	or     %al,%cl
   5d583:	mov    %r12,0x68(%rsp)
   5d588:	mov    %r13,0x30(%rsp)
   5d58d:	jne    5d5bf <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1cf>
   5d58f:	lea    0x48(%rsp),%rdi
   5d594:	mov    %r15,%rsi
   5d597:	mov    %r14,%rdx
   5d59a:	call   5b040 <main::checklist::item>
   5d59f:	cmpq   $0x0,0x48(%rsp)
   5d5a5:	je     5d5bf <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1cf>
   5d5a7:	lea    -0x2cfea(%rip),%rdi        # 305c4 <anon.c5ba1dc4772efe4f6fd33593b1d269bf.2244.llvm.10995119215567640538+0x1c>
   5d5ae:	mov    %r15,%rsi
   5d5b1:	mov    %r14,%rdx
   5d5b4:	call   5e1c0 <<&str as core::str::pattern::Pattern>::is_contained_in>
   5d5b9:	mov    %eax,0xc(%rsp)
   5d5bd:	jmp    5d5c7 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1d7>
   5d5bf:	movl   $0x0,0xc(%rsp)
   5d5c7:	mov    $0x2,%al
   5d5c9:	mov    %eax,0x2c(%rsp)
   5d5cd:	xor    %ebp,%ebp
   5d5cf:	movzbl 0x8(%rsp),%eax
   5d5d4:	mov    %eax,0x44(%rsp)
   5d5d8:	xor    %eax,%eax
   5d5da:	movq   $0x0,0x38(%rsp)
   5d5e3:	xor    %r13d,%r13d
   5d5e6:	mov    %rbx,0x20(%rsp)
   5d5eb:	jmp    5d601 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x211>
   5d5ed:	incq   0x38(%rsp)
   5d5f2:	mov    %r10d,%eax
   5d5f5:	mov    %r8,%r13
   5d5f8:	test   %r9b,%r9b
   5d5fb:	jne    5db72 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x782>
   5d601:	mov    %rax,0x70(%rsp)
   5d606:	cmp    %rbp,%r14
   5d609:	jae    5d618 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x228>
   5d60b:	mov    %rbp,%r8
   5d60e:	jmp    5d67a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x28a>
   5d610:	mov    %r8,%rbp
   5d613:	cmp    %r14,%r8
   5d616:	ja     5d67a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x28a>
   5d618:	mov    %r14,%rax
   5d61b:	sub    %rbp,%rax
   5d61e:	lea    (%r15,%rbp,1),%r12
   5d622:	cmp    $0xf,%rax
   5d626:	ja     5d641 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x251>
   5d628:	cmp    %rbp,%r14
   5d62b:	je     5d677 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x287>
   5d62d:	xor    %edx,%edx
   5d62f:	nop
   5d630:	cmpb   $0xa,(%r12,%rdx,1)
   5d635:	je     5d656 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x266>
   5d637:	inc    %rdx
   5d63a:	cmp    %rdx,%rax
   5d63d:	jne    5d630 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x240>
   5d63f:	jmp    5d677 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x287>
   5d641:	mov    $0xa,%edi
   5d646:	mov    %r12,%rsi
   5d649:	mov    %rax,%rdx
   5d64c:	call   *0x96a76(%rip)        # f40c8 <_DYNAMIC+0x298>
   5d652:	test   $0x1,%al
   5d654:	je     5d677 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x287>
   5d656:	lea    (%rdx,%rbp,1),%r8
   5d65a:	inc    %r8
   5d65d:	add    %rdx,%rbp
   5d660:	cmp    %r14,%rbp
   5d663:	jae    5d610 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x220>
   5d665:	cmpb   $0xa,(%r12,%rdx,1)
   5d66a:	jne    5d610 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x220>
   5d66c:	xor    %r9d,%r9d
   5d66f:	mov    %r8,%rbp
   5d672:	mov    %r8,%rcx
   5d675:	jmp    5d68f <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x29f>
   5d677:	mov    %r14,%r8
   5d67a:	mov    $0x1,%r9b
   5d67d:	mov    %r8,%rbp
   5d680:	mov    %r13,%r8
   5d683:	mov    %r14,%rcx
   5d686:	cmp    %r13,%r14
   5d689:	je     5db72 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x782>
   5d68f:	mov    %rcx,%rax
   5d692:	xor    %r12d,%r12d
   5d695:	sub    %r13,%rax
   5d698:	je     5d6a7 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x2b7>
   5d69a:	cmpb   $0xa,-0x1(%r15,%rcx,1)
   5d6a0:	sete   %r12b
   5d6a4:	neg    %r12
   5d6a7:	add    %rax,%r12
   5d6aa:	sete   %r10b
   5d6ae:	je     5d5f2 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x202>
   5d6b4:	add    %r15,%r13
   5d6b7:	cmpb   $0x0,0x8(%rsp)
   5d6bc:	je     5d6fb <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x30b>
   5d6be:	cmpl   $0x1,0x44(%rsp)
   5d6c3:	jne    5d729 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x339>
   5d6c5:	cmp    $0x1,%r12
   5d6c9:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d6cf:	cmpb   $0x20,0x1(%r13)
   5d6d4:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d6da:	mov    0x30(%rsp),%rax
   5d6df:	cmp    %al,0x0(%r13)
   5d6e3:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d6e9:	cmp    $0x2,%r12
   5d6ed:	je     5d712 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x322>
   5d6ef:	cmpb   $0xbf,0x2(%r13)
   5d6f4:	jg     5d712 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x322>
   5d6f6:	jmp    5dbbe <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x7ce>
   5d6fb:	cmp    $0x1,%r12
   5d6ff:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d705:	cmpw   $0x202d,0x0(%r13)
   5d70c:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d712:	lea    -0x2(%r12),%r11
   5d717:	lea    0x2(%r13),%rsi
   5d71b:	cmp    $0x400,%r11
   5d722:	jbe    5d788 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x398>
   5d724:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d729:	mov    %r10b,0x18(%rsp)
   5d72e:	mov    %r9d,0x10(%rsp)
   5d733:	mov    %r8,%rbx
   5d736:	lea    0x48(%rsp),%rdi
   5d73b:	mov    %r13,%rsi
   5d73e:	mov    %r12,%rdx
   5d741:	call   5adb0 <main::wrapped_list::ordered_item>
   5d746:	mov    0x50(%rsp),%rsi
   5d74b:	test   %rsi,%rsi
   5d74e:	je     5db99 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x7a9>
   5d754:	mov    0x30(%rsp),%rax
   5d759:	cmp    %al,0x48(%rsp)
   5d75d:	mov    %rbx,%r8
   5d760:	mov    0x20(%rsp),%rbx
   5d765:	mov    0x10(%rsp),%r9d
   5d76a:	movzbl 0x18(%rsp),%r10d
   5d770:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d776:	mov    0x58(%rsp),%r11
   5d77b:	cmp    $0x400,%r11
   5d782:	ja     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d788:	cmpb   $0x0,0xc(%rsp)
   5d78d:	je     5d856 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x466>
   5d793:	cmp    $0x6,%r12
   5d797:	jb     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d79d:	cmpb   $0x2d,0x0(%r13)
   5d7a2:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7a8:	cmpb   $0x20,0x1(%r13)
   5d7ad:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7b3:	cmpb   $0x5b,0x2(%r13)
   5d7b8:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7be:	movzbl 0x3(%r13),%eax
   5d7c3:	cmp    $0x78,%eax
   5d7c6:	je     5d7d6 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x3e6>
   5d7c8:	cmp    $0x58,%eax
   5d7cb:	je     5d7d6 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x3e6>
   5d7cd:	cmp    $0x20,%eax
   5d7d0:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7d6:	cmpb   $0x5d,0x4(%r13)
   5d7db:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7e1:	cmp    $0x6,%r12
   5d7e5:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7eb:	cmpb   $0x20,0x5(%r13)
   5d7f0:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d7f6:	movzbl 0x6(%r13),%edi
   5d7fb:	cmp    $0xbf,%dil
   5d7ff:	jle    5dba3 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x7b3>
   5d805:	test   %dil,%dil
   5d808:	jns    5d9d1 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x5e1>
   5d80e:	mov    %edi,%eax
   5d810:	and    $0x1f,%eax
   5d813:	movzbl 0x7(%r13),%edx
   5d818:	and    $0x3f,%edx
   5d81b:	cmp    $0xdf,%dil
   5d81f:	jbe    5d8c7 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x4d7>
   5d825:	movzbl 0x8(%r13),%ecx
   5d82a:	shl    $0x6,%edx
   5d82d:	and    $0x3f,%ecx
   5d830:	or     %edx,%ecx
   5d832:	cmp    $0xf0,%dil
   5d836:	jb     5d9ca <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x5da>
   5d83c:	movzbl 0x9(%r13),%edi
   5d841:	and    $0x7,%eax
   5d844:	shl    $0x12,%eax
   5d847:	shl    $0x6,%ecx
   5d84a:	and    $0x3f,%edi
   5d84d:	or     %ecx,%edi
   5d84f:	or     %eax,%edi
   5d851:	jmp    5d9d1 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x5e1>
   5d856:	cmp    $0x2,%r11
   5d85a:	jae    5d860 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x470>
   5d85c:	xor    %eax,%eax
   5d85e:	jmp    5d870 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x480>
   5d860:	cmpw   $0x2a2a,(%rsi)
   5d865:	jne    5d87c <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x48c>
   5d867:	add    $0xfffffffffffffffe,%r11
   5d86b:	mov    $0x2,%eax
   5d870:	test   %r11,%r11
   5d873:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d879:	add    %rax,%rsi
   5d87c:	movzbl (%rsi),%edi
   5d87f:	test   %dil,%dil
   5d882:	jns    5d8da <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x4ea>
   5d884:	mov    %edi,%eax
   5d886:	and    $0x1f,%eax
   5d889:	movzbl 0x1(%rsi),%edx
   5d88d:	and    $0x3f,%edx
   5d890:	cmp    $0xdf,%dil
   5d894:	jbe    5d8be <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x4ce>
   5d896:	movzbl 0x2(%rsi),%ecx
   5d89a:	shl    $0x6,%edx
   5d89d:	and    $0x3f,%ecx
   5d8a0:	or     %edx,%ecx
   5d8a2:	cmp    $0xf0,%dil
   5d8a6:	jb     5d8d3 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x4e3>
   5d8a8:	movzbl 0x3(%rsi),%edi
   5d8ac:	and    $0x7,%eax
   5d8af:	shl    $0x12,%eax
   5d8b2:	shl    $0x6,%ecx
   5d8b5:	and    $0x3f,%edi
   5d8b8:	or     %ecx,%edi
   5d8ba:	or     %eax,%edi
   5d8bc:	jmp    5d8da <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x4ea>
   5d8be:	shl    $0x6,%eax
   5d8c1:	or     %edx,%eax
   5d8c3:	mov    %eax,%edi
   5d8c5:	jmp    5d8da <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x4ea>
   5d8c7:	shl    $0x6,%eax
   5d8ca:	or     %edx,%eax
   5d8cc:	mov    %eax,%edi
   5d8ce:	jmp    5d9d1 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x5e1>
   5d8d3:	shl    $0xc,%eax
   5d8d6:	or     %eax,%ecx
   5d8d8:	mov    %ecx,%edi
   5d8da:	mov    %edi,%eax
   5d8dc:	and    $0xffffffdf,%eax
   5d8df:	add    $0xffffffbf,%eax
   5d8e2:	cmp    $0x1a,%eax
   5d8e5:	jb     5db39 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x749>
   5d8eb:	cmp    $0xaa,%edi
   5d8f1:	jae    5d901 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x511>
   5d8f3:	cmp    $0x8000,%r14
   5d8fa:	jae    5d947 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x557>
   5d8fc:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d901:	mov    %r8,0x10(%rsp)
   5d906:	mov    %r9d,%r12d
   5d909:	mov    %r10d,%r13d
   5d90c:	mov    %rsi,%rbx
   5d90f:	mov    %r11,0x18(%rsp)
   5d914:	call   *0x96806(%rip)        # f4120 <_DYNAMIC+0x2f0>
   5d91a:	mov    0x18(%rsp),%r11
   5d91f:	mov    %rbx,%rsi
   5d922:	mov    %r13d,%r10d
   5d925:	mov    %r12d,%r9d
   5d928:	mov    0x10(%rsp),%r8
   5d92d:	mov    0x20(%rsp),%rbx
   5d932:	cmp    $0x8000,%r14
   5d939:	jb     5db31 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x741>
   5d93f:	test   %al,%al
   5d941:	jne    5db31 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x741>
   5d947:	cmpb   $0x5b,(%rsi)
   5d94a:	jne    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d950:	cmp    $0x3,%r11
   5d954:	jae    5d960 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x570>
   5d956:	dec    %r11
   5d959:	jne    5d978 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x588>
   5d95b:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d960:	cmpw   $0x5d78,0x1(%rsi)
   5d966:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d96c:	cmpw   $0x5d58,0x1(%rsi)
   5d972:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d978:	movzbl 0x1(%rsi),%edi
   5d97c:	test   %dil,%dil
   5d97f:	jns    5dafb <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x70b>
   5d985:	mov    %edi,%eax
   5d987:	and    $0x1f,%eax
   5d98a:	movzbl 0x2(%rsi),%edx
   5d98e:	and    $0x3f,%edx
   5d991:	cmp    $0xdf,%dil
   5d995:	jbe    5daeb <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6fb>
   5d99b:	movzbl 0x3(%rsi),%ecx
   5d99f:	shl    $0x6,%edx
   5d9a2:	and    $0x3f,%ecx
   5d9a5:	or     %edx,%ecx
   5d9a7:	cmp    $0xf0,%dil
   5d9ab:	jb     5daf4 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x704>
   5d9b1:	movzbl 0x4(%rsi),%edi
   5d9b5:	and    $0x7,%eax
   5d9b8:	shl    $0x12,%eax
   5d9bb:	shl    $0x6,%ecx
   5d9be:	and    $0x3f,%edi
   5d9c1:	or     %ecx,%edi
   5d9c3:	or     %eax,%edi
   5d9c5:	jmp    5dafb <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x70b>
   5d9ca:	shl    $0xc,%eax
   5d9cd:	or     %eax,%ecx
   5d9cf:	mov    %ecx,%edi
   5d9d1:	mov    %edi,%eax
   5d9d3:	and    $0xffffffdf,%eax
   5d9d6:	add    $0xffffffbf,%eax
   5d9d9:	cmp    $0x1a,%eax
   5d9dc:	jb     5da18 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x628>
   5d9de:	cmp    $0xaa,%edi
   5d9e4:	jb     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5d9ea:	mov    %r8,0x10(%rsp)
   5d9ef:	mov    %r9d,%ebx
   5d9f2:	mov    %r10b,0x18(%rsp)
   5d9f7:	call   *0x96723(%rip)        # f4120 <_DYNAMIC+0x2f0>
   5d9fd:	movzbl 0x18(%rsp),%r10d
   5da03:	mov    %ebx,%r9d
   5da06:	mov    0x10(%rsp),%r8
   5da0b:	mov    0x20(%rsp),%rbx
   5da10:	test   %al,%al
   5da12:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5da18:	movzbl -0x1(%r13,%r12,1),%eax
   5da1e:	test   %al,%al
   5da20:	jns    5da63 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x673>
   5da22:	movzbl -0x2(%r13,%r12,1),%ecx
   5da28:	cmp    $0xc0,%cl
   5da2b:	jge    5da4b <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x65b>
   5da2d:	movzbl -0x3(%r13,%r12,1),%edx
   5da33:	cmp    $0xc0,%dl
   5da36:	jge    5da50 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x660>
   5da38:	movzbl -0x4(%r13,%r12,1),%esi
   5da3e:	and    $0x7,%esi
   5da41:	shl    $0x6,%esi
   5da44:	and    $0x3f,%edx
   5da47:	or     %esi,%edx
   5da49:	jmp    5da53 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x663>
   5da4b:	and    $0x1f,%ecx
   5da4e:	jmp    5da5b <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x66b>
   5da50:	and    $0xf,%edx
   5da53:	shl    $0x6,%edx
   5da56:	and    $0x3f,%ecx
   5da59:	or     %edx,%ecx
   5da5b:	shl    $0x6,%ecx
   5da5e:	and    $0x3f,%eax
   5da61:	or     %ecx,%eax
   5da63:	cmp    $0x20,%eax
   5da66:	ja     5da7e <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x68e>
   5da68:	mov    %eax,%ecx
   5da6a:	movabs $0x100003e00,%rdx
   5da74:	bt     %rcx,%rdx
   5da78:	jb     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5da7e:	cmp    $0x85,%eax
   5da83:	jb     5db39 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x749>
   5da89:	mov    %eax,%ecx
   5da8b:	shr    $0x8,%ecx
   5da8e:	cmp    $0x1f,%ecx
   5da91:	jg     5daaa <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6ba>
   5da93:	test   %ecx,%ecx
   5da95:	je     5dac2 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6d2>
   5da97:	cmp    $0x16,%ecx
   5da9a:	jne    5db39 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x749>
   5daa0:	cmp    $0x1680,%eax
   5daa5:	sete   %al
   5daa8:	jmp    5dae2 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6f2>
   5daaa:	cmp    $0x20,%ecx
   5daad:	je     5dad2 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6e2>
   5daaf:	cmp    $0x30,%ecx
   5dab2:	jne    5db39 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x749>
   5dab8:	cmp    $0x3000,%eax
   5dabd:	sete   %al
   5dac0:	jmp    5dae2 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6f2>
   5dac2:	movzbl %al,%eax
   5dac5:	mov    0x9665c(%rip),%rcx        # f4128 <_DYNAMIC+0x2f8>
   5dacc:	movzbl (%rcx,%rax,1),%eax
   5dad0:	jmp    5dae2 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x6f2>
   5dad2:	movzbl %al,%eax
   5dad5:	mov    0x9664c(%rip),%rcx        # f4128 <_DYNAMIC+0x2f8>
   5dadc:	movzbl (%rcx,%rax,1),%eax
   5dae0:	shr    $1,%al
   5dae2:	test   $0x1,%al
   5dae4:	je     5db39 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x749>
   5dae6:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5daeb:	shl    $0x6,%eax
   5daee:	or     %edx,%eax
   5daf0:	mov    %eax,%edi
   5daf2:	jmp    5dafb <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x70b>
   5daf4:	shl    $0xc,%eax
   5daf7:	or     %eax,%ecx
   5daf9:	mov    %ecx,%edi
   5dafb:	mov    %edi,%eax
   5dafd:	and    $0xffffffdf,%eax
   5db00:	add    $0xffffffbf,%eax
   5db03:	cmp    $0x1a,%eax
   5db06:	jb     5db39 <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x749>
   5db08:	cmp    $0xaa,%edi
   5db0e:	jb     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5db14:	mov    %r8,%rbx
   5db17:	mov    %r9d,%r12d
   5db1a:	mov    %r10d,%r13d
   5db1d:	call   *0x965fd(%rip)        # f4120 <_DYNAMIC+0x2f0>
   5db23:	mov    %r13d,%r10d
   5db26:	mov    %r12d,%r9d
   5db29:	mov    %rbx,%r8
   5db2c:	mov    0x20(%rsp),%rbx
   5db31:	test   %al,%al
   5db33:	je     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5db39:	cmpq   $0x0,0x38(%rsp)
   5db3f:	je     5d5ed <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1fd>
   5db45:	mov    0x70(%rsp),%rdx
   5db4a:	mov    %edx,%eax
   5db4c:	and    $0x1,%al
   5db4e:	mov    0x2c(%rsp),%ecx
   5db52:	cmp    $0x2,%cl
   5db55:	movzbl %cl,%ecx
   5db58:	movzbl %al,%eax
   5db5b:	cmovne %ecx,%eax
   5db5e:	mov    %eax,0x2c(%rsp)
   5db62:	xor    %al,%dl
   5db64:	test   $0x1,%dl
   5db67:	je     5d5ed <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1fd>
   5db6d:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5db72:	mov    0x38(%rsp),%rcx
   5db77:	cmp    0x68(%rsp),%rcx
   5db7c:	jb     5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5db82:	mov    0x8(%rsp),%eax
   5db86:	mov    %al,(%rbx)
   5db88:	mov    0x30(%rsp),%rax
   5db8d:	mov    %al,0x1(%rbx)
   5db90:	mov    %rcx,0x8(%rbx)
   5db94:	jmp    5d40d <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1d>
   5db99:	mov    0x20(%rsp),%rbx
   5db9e:	jmp    5d40a <main::old::fences::flat_list_with::<false, main::old::lf::{closure#0}>+0x1a>
   5dba3:	lea    0x7ea16(%rip),%r8        # dc5c0 <anon.8f41d7c7c50ccbd1fe45bd634df5dc5c.25.llvm.4658700848218263181>
   5dbaa:	mov    $0x6,%edx
   5dbaf:	mov    %r13,%rdi
   5dbb2:	mov    %r12,%rsi
   5dbb5:	mov    %r12,%rcx
   5dbb8:	call   *0x96502(%rip)        # f40c0 <_DYNAMIC+0x290>
   5dbbe:	lea    0x7e9cb(%rip),%r8        # dc590 <anon.8f41d7c7c50ccbd1fe45bd634df5dc5c.20.llvm.4658700848218263181>
   5dbc5:	mov    $0x2,%edx
   5dbca:	mov    %r13,%rdi
   5dbcd:	mov    %r12,%rsi
   5dbd0:	mov    %r12,%rcx
   5dbd3:	call   *0x964e7(%rip)        # f40c0 <_DYNAMIC+0x290>

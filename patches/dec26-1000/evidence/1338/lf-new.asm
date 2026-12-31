
/tmp/crlf-proof-bench/bench-v2:     file format elf64-x86-64


Disassembly of section .text:

000000000005c250 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>>:
   5c250:	push   %rbp
   5c251:	push   %r15
   5c253:	push   %r14
   5c255:	push   %r13
   5c257:	push   %r12
   5c259:	push   %rbx
   5c25a:	sub    $0x78,%rsp
   5c25e:	mov    %rdi,%rbx
   5c261:	cmp    $0x4000,%rdx
   5c268:	jae    5c27f <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x2f>
   5c26a:	movb   $0xff,(%rbx)
   5c26d:	mov    %rbx,%rax
   5c270:	add    $0x78,%rsp
   5c274:	pop    %rbx
   5c275:	pop    %r12
   5c277:	pop    %r13
   5c279:	pop    %r14
   5c27b:	pop    %r15
   5c27d:	pop    %rbp
   5c27e:	ret
   5c27f:	mov    %rdx,%r14
   5c282:	mov    %rsi,%r15
   5c285:	movzwl (%rsi),%ebp
   5c288:	mov    $0x41,%r12d
   5c28e:	cmp    $0x202d,%ebp
   5c294:	je     5c2bf <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6f>
   5c296:	cmpb   $0x20,0x1(%r15)
   5c29b:	jne    5c2c9 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x79>
   5c29d:	movzbl (%r15),%r13d
   5c2a1:	cmp    $0x2d,%r13
   5c2a5:	ja     5c2c9 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x79>
   5c2a7:	movabs $0x2c0000000000,%rax
   5c2b1:	bt     %r13,%rax
   5c2b5:	jae    5c2c9 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x79>
   5c2b7:	mov    $0x1,%al
   5c2b9:	mov    %eax,0x8(%rsp)
   5c2bd:	jmp    5c2f3 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xa3>
   5c2bf:	movl   $0x0,0x8(%rsp)
   5c2c7:	jmp    5c2f3 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xa3>
   5c2c9:	lea    0x48(%rsp),%rdi
   5c2ce:	mov    %r15,%rsi
   5c2d1:	mov    %r14,%rdx
   5c2d4:	call   5adb0 <main::wrapped_list::ordered_item>
   5c2d9:	cmpq   $0x0,0x50(%rsp)
   5c2df:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c2e1:	movzbl 0x48(%rsp),%r13d
   5c2e7:	mov    $0x2,%al
   5c2e9:	mov    %eax,0x8(%rsp)
   5c2ed:	mov    $0x100,%r12d
   5c2f3:	lea    (%r15,%r14,1),%rax
   5c2f7:	mov    %r15,%rcx
   5c2fa:	jmp    5c315 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xc5>
   5c2fc:	nopl   0x0(%rax)
   5c300:	inc    %rcx
   5c303:	cmp    $0xd,%edx
   5c306:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c30c:	cmp    $0x3c,%edx
   5c30f:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c315:	cmp    %rax,%rcx
   5c318:	je     5c398 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x148>
   5c31a:	movzbl (%rcx),%edx
   5c31d:	test   %dl,%dl
   5c31f:	jns    5c300 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xb0>
   5c321:	mov    %edx,%esi
   5c323:	and    $0x1f,%esi
   5c326:	movzbl 0x1(%rcx),%r8d
   5c32b:	and    $0x3f,%r8d
   5c32f:	cmp    $0xdf,%dl
   5c332:	jbe    5c369 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x119>
   5c334:	movzbl 0x2(%rcx),%edi
   5c338:	shl    $0x6,%r8d
   5c33c:	and    $0x3f,%edi
   5c33f:	or     %r8d,%edi
   5c342:	cmp    $0xf0,%dl
   5c345:	jb     5c37f <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x12f>
   5c347:	movzbl 0x3(%rcx),%edx
   5c34b:	add    $0x4,%rcx
   5c34f:	and    $0x7,%esi
   5c352:	shl    $0x12,%esi
   5c355:	shl    $0x6,%edi
   5c358:	and    $0x3f,%edx
   5c35b:	or     %edi,%edx
   5c35d:	or     %esi,%edx
   5c35f:	cmp    $0xd,%edx
   5c362:	jne    5c30c <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xbc>
   5c364:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c369:	add    $0x2,%rcx
   5c36d:	shl    $0x6,%esi
   5c370:	or     %r8d,%esi
   5c373:	mov    %esi,%edx
   5c375:	cmp    $0xd,%edx
   5c378:	jne    5c30c <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xbc>
   5c37a:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c37f:	add    $0x3,%rcx
   5c383:	shl    $0xc,%esi
   5c386:	or     %esi,%edi
   5c388:	mov    %edi,%edx
   5c38a:	cmp    $0xd,%edx
   5c38d:	jne    5c30c <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0xbc>
   5c393:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c398:	lea    -0x2bde5(%rip),%rdi        # 305ba <anon.c5ba1dc4772efe4f6fd33593b1d269bf.2244.llvm.10995119215567640538+0x12>
   5c39f:	mov    %r15,%rsi
   5c3a2:	mov    %r14,%rdx
   5c3a5:	call   5d0c0 <<&str as core::str::pattern::Pattern>::is_contained_in>
   5c3aa:	test   %al,%al
   5c3ac:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c3b2:	lea    -0x2bdfd(%rip),%rdi        # 305bc <anon.c5ba1dc4772efe4f6fd33593b1d269bf.2244.llvm.10995119215567640538+0x14>
   5c3b9:	mov    %r15,%rsi
   5c3bc:	mov    %r14,%rdx
   5c3bf:	call   5d0c0 <<&str as core::str::pattern::Pattern>::is_contained_in>
   5c3c4:	test   %al,%al
   5c3c6:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c3cc:	movzwl %bp,%eax
   5c3cf:	cmp    $0x202d,%eax
   5c3d4:	setne  %al
   5c3d7:	cmp    $0x8000,%r14
   5c3de:	setb   %cl
   5c3e1:	or     %al,%cl
   5c3e3:	mov    %r12,0x68(%rsp)
   5c3e8:	mov    %r13,0x30(%rsp)
   5c3ed:	jne    5c41f <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1cf>
   5c3ef:	lea    0x48(%rsp),%rdi
   5c3f4:	mov    %r15,%rsi
   5c3f7:	mov    %r14,%rdx
   5c3fa:	call   5b040 <main::checklist::item>
   5c3ff:	cmpq   $0x0,0x48(%rsp)
   5c405:	je     5c41f <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1cf>
   5c407:	lea    -0x2be50(%rip),%rdi        # 305be <anon.c5ba1dc4772efe4f6fd33593b1d269bf.2244.llvm.10995119215567640538+0x16>
   5c40e:	mov    %r15,%rsi
   5c411:	mov    %r14,%rdx
   5c414:	call   5d0c0 <<&str as core::str::pattern::Pattern>::is_contained_in>
   5c419:	mov    %eax,0xc(%rsp)
   5c41d:	jmp    5c427 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1d7>
   5c41f:	movl   $0x0,0xc(%rsp)
   5c427:	mov    $0x2,%al
   5c429:	mov    %eax,0x2c(%rsp)
   5c42d:	xor    %ebp,%ebp
   5c42f:	movzbl 0x8(%rsp),%eax
   5c434:	mov    %eax,0x44(%rsp)
   5c438:	xor    %eax,%eax
   5c43a:	movq   $0x0,0x38(%rsp)
   5c443:	xor    %r13d,%r13d
   5c446:	mov    %rbx,0x20(%rsp)
   5c44b:	jmp    5c461 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x211>
   5c44d:	incq   0x38(%rsp)
   5c452:	mov    %r10d,%eax
   5c455:	mov    %r8,%r13
   5c458:	test   %r9b,%r9b
   5c45b:	jne    5c9d2 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x782>
   5c461:	mov    %rax,0x70(%rsp)
   5c466:	cmp    %rbp,%r14
   5c469:	jae    5c478 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x228>
   5c46b:	mov    %rbp,%r8
   5c46e:	jmp    5c4da <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x28a>
   5c470:	mov    %r8,%rbp
   5c473:	cmp    %r14,%r8
   5c476:	ja     5c4da <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x28a>
   5c478:	mov    %r14,%rax
   5c47b:	sub    %rbp,%rax
   5c47e:	lea    (%r15,%rbp,1),%r12
   5c482:	cmp    $0xf,%rax
   5c486:	ja     5c4a1 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x251>
   5c488:	cmp    %rbp,%r14
   5c48b:	je     5c4d7 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x287>
   5c48d:	xor    %edx,%edx
   5c48f:	nop
   5c490:	cmpb   $0xa,(%r12,%rdx,1)
   5c495:	je     5c4b6 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x266>
   5c497:	inc    %rdx
   5c49a:	cmp    %rdx,%rax
   5c49d:	jne    5c490 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x240>
   5c49f:	jmp    5c4d7 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x287>
   5c4a1:	mov    $0xa,%edi
   5c4a6:	mov    %r12,%rsi
   5c4a9:	mov    %rax,%rdx
   5c4ac:	call   *0x97c16(%rip)        # f40c8 <_DYNAMIC+0x298>
   5c4b2:	test   $0x1,%al
   5c4b4:	je     5c4d7 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x287>
   5c4b6:	lea    (%rdx,%rbp,1),%r8
   5c4ba:	inc    %r8
   5c4bd:	add    %rdx,%rbp
   5c4c0:	cmp    %r14,%rbp
   5c4c3:	jae    5c470 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x220>
   5c4c5:	cmpb   $0xa,(%r12,%rdx,1)
   5c4ca:	jne    5c470 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x220>
   5c4cc:	xor    %r9d,%r9d
   5c4cf:	mov    %r8,%rbp
   5c4d2:	mov    %r8,%rcx
   5c4d5:	jmp    5c4ef <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x29f>
   5c4d7:	mov    %r14,%r8
   5c4da:	mov    $0x1,%r9b
   5c4dd:	mov    %r8,%rbp
   5c4e0:	mov    %r13,%r8
   5c4e3:	mov    %r14,%rcx
   5c4e6:	cmp    %r13,%r14
   5c4e9:	je     5c9d2 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x782>
   5c4ef:	mov    %rcx,%rax
   5c4f2:	xor    %r12d,%r12d
   5c4f5:	sub    %r13,%rax
   5c4f8:	je     5c507 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x2b7>
   5c4fa:	cmpb   $0xa,-0x1(%r15,%rcx,1)
   5c500:	sete   %r12b
   5c504:	neg    %r12
   5c507:	add    %rax,%r12
   5c50a:	sete   %r10b
   5c50e:	je     5c452 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x202>
   5c514:	add    %r15,%r13
   5c517:	cmpb   $0x0,0x8(%rsp)
   5c51c:	je     5c55b <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x30b>
   5c51e:	cmpl   $0x1,0x44(%rsp)
   5c523:	jne    5c589 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x339>
   5c525:	cmp    $0x1,%r12
   5c529:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c52f:	cmpb   $0x20,0x1(%r13)
   5c534:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c53a:	mov    0x30(%rsp),%rax
   5c53f:	cmp    %al,0x0(%r13)
   5c543:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c549:	cmp    $0x2,%r12
   5c54d:	je     5c572 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x322>
   5c54f:	cmpb   $0xbf,0x2(%r13)
   5c554:	jg     5c572 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x322>
   5c556:	jmp    5ca1e <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x7ce>
   5c55b:	cmp    $0x1,%r12
   5c55f:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c565:	cmpw   $0x202d,0x0(%r13)
   5c56c:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c572:	lea    -0x2(%r12),%r11
   5c577:	lea    0x2(%r13),%rsi
   5c57b:	cmp    $0x400,%r11
   5c582:	jbe    5c5e8 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x398>
   5c584:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c589:	mov    %r10b,0x18(%rsp)
   5c58e:	mov    %r9d,0x10(%rsp)
   5c593:	mov    %r8,%rbx
   5c596:	lea    0x48(%rsp),%rdi
   5c59b:	mov    %r13,%rsi
   5c59e:	mov    %r12,%rdx
   5c5a1:	call   5adb0 <main::wrapped_list::ordered_item>
   5c5a6:	mov    0x50(%rsp),%rsi
   5c5ab:	test   %rsi,%rsi
   5c5ae:	je     5c9f9 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x7a9>
   5c5b4:	mov    0x30(%rsp),%rax
   5c5b9:	cmp    %al,0x48(%rsp)
   5c5bd:	mov    %rbx,%r8
   5c5c0:	mov    0x20(%rsp),%rbx
   5c5c5:	mov    0x10(%rsp),%r9d
   5c5ca:	movzbl 0x18(%rsp),%r10d
   5c5d0:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c5d6:	mov    0x58(%rsp),%r11
   5c5db:	cmp    $0x400,%r11
   5c5e2:	ja     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c5e8:	cmpb   $0x0,0xc(%rsp)
   5c5ed:	je     5c6b6 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x466>
   5c5f3:	cmp    $0x6,%r12
   5c5f7:	jb     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c5fd:	cmpb   $0x2d,0x0(%r13)
   5c602:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c608:	cmpb   $0x20,0x1(%r13)
   5c60d:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c613:	cmpb   $0x5b,0x2(%r13)
   5c618:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c61e:	movzbl 0x3(%r13),%eax
   5c623:	cmp    $0x78,%eax
   5c626:	je     5c636 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x3e6>
   5c628:	cmp    $0x58,%eax
   5c62b:	je     5c636 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x3e6>
   5c62d:	cmp    $0x20,%eax
   5c630:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c636:	cmpb   $0x5d,0x4(%r13)
   5c63b:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c641:	cmp    $0x6,%r12
   5c645:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c64b:	cmpb   $0x20,0x5(%r13)
   5c650:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c656:	movzbl 0x6(%r13),%edi
   5c65b:	cmp    $0xbf,%dil
   5c65f:	jle    5ca03 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x7b3>
   5c665:	test   %dil,%dil
   5c668:	jns    5c831 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x5e1>
   5c66e:	mov    %edi,%eax
   5c670:	and    $0x1f,%eax
   5c673:	movzbl 0x7(%r13),%edx
   5c678:	and    $0x3f,%edx
   5c67b:	cmp    $0xdf,%dil
   5c67f:	jbe    5c727 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x4d7>
   5c685:	movzbl 0x8(%r13),%ecx
   5c68a:	shl    $0x6,%edx
   5c68d:	and    $0x3f,%ecx
   5c690:	or     %edx,%ecx
   5c692:	cmp    $0xf0,%dil
   5c696:	jb     5c82a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x5da>
   5c69c:	movzbl 0x9(%r13),%edi
   5c6a1:	and    $0x7,%eax
   5c6a4:	shl    $0x12,%eax
   5c6a7:	shl    $0x6,%ecx
   5c6aa:	and    $0x3f,%edi
   5c6ad:	or     %ecx,%edi
   5c6af:	or     %eax,%edi
   5c6b1:	jmp    5c831 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x5e1>
   5c6b6:	cmp    $0x2,%r11
   5c6ba:	jae    5c6c0 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x470>
   5c6bc:	xor    %eax,%eax
   5c6be:	jmp    5c6d0 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x480>
   5c6c0:	cmpw   $0x2a2a,(%rsi)
   5c6c5:	jne    5c6dc <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x48c>
   5c6c7:	add    $0xfffffffffffffffe,%r11
   5c6cb:	mov    $0x2,%eax
   5c6d0:	test   %r11,%r11
   5c6d3:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c6d9:	add    %rax,%rsi
   5c6dc:	movzbl (%rsi),%edi
   5c6df:	test   %dil,%dil
   5c6e2:	jns    5c73a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x4ea>
   5c6e4:	mov    %edi,%eax
   5c6e6:	and    $0x1f,%eax
   5c6e9:	movzbl 0x1(%rsi),%edx
   5c6ed:	and    $0x3f,%edx
   5c6f0:	cmp    $0xdf,%dil
   5c6f4:	jbe    5c71e <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x4ce>
   5c6f6:	movzbl 0x2(%rsi),%ecx
   5c6fa:	shl    $0x6,%edx
   5c6fd:	and    $0x3f,%ecx
   5c700:	or     %edx,%ecx
   5c702:	cmp    $0xf0,%dil
   5c706:	jb     5c733 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x4e3>
   5c708:	movzbl 0x3(%rsi),%edi
   5c70c:	and    $0x7,%eax
   5c70f:	shl    $0x12,%eax
   5c712:	shl    $0x6,%ecx
   5c715:	and    $0x3f,%edi
   5c718:	or     %ecx,%edi
   5c71a:	or     %eax,%edi
   5c71c:	jmp    5c73a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x4ea>
   5c71e:	shl    $0x6,%eax
   5c721:	or     %edx,%eax
   5c723:	mov    %eax,%edi
   5c725:	jmp    5c73a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x4ea>
   5c727:	shl    $0x6,%eax
   5c72a:	or     %edx,%eax
   5c72c:	mov    %eax,%edi
   5c72e:	jmp    5c831 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x5e1>
   5c733:	shl    $0xc,%eax
   5c736:	or     %eax,%ecx
   5c738:	mov    %ecx,%edi
   5c73a:	mov    %edi,%eax
   5c73c:	and    $0xffffffdf,%eax
   5c73f:	add    $0xffffffbf,%eax
   5c742:	cmp    $0x1a,%eax
   5c745:	jb     5c999 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x749>
   5c74b:	cmp    $0xaa,%edi
   5c751:	jae    5c761 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x511>
   5c753:	cmp    $0x8000,%r14
   5c75a:	jae    5c7a7 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x557>
   5c75c:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c761:	mov    %r8,0x10(%rsp)
   5c766:	mov    %r9d,%r12d
   5c769:	mov    %r10d,%r13d
   5c76c:	mov    %rsi,%rbx
   5c76f:	mov    %r11,0x18(%rsp)
   5c774:	call   *0x979a6(%rip)        # f4120 <_DYNAMIC+0x2f0>
   5c77a:	mov    0x18(%rsp),%r11
   5c77f:	mov    %rbx,%rsi
   5c782:	mov    %r13d,%r10d
   5c785:	mov    %r12d,%r9d
   5c788:	mov    0x10(%rsp),%r8
   5c78d:	mov    0x20(%rsp),%rbx
   5c792:	cmp    $0x8000,%r14
   5c799:	jb     5c991 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x741>
   5c79f:	test   %al,%al
   5c7a1:	jne    5c991 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x741>
   5c7a7:	cmpb   $0x5b,(%rsi)
   5c7aa:	jne    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c7b0:	cmp    $0x3,%r11
   5c7b4:	jae    5c7c0 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x570>
   5c7b6:	dec    %r11
   5c7b9:	jne    5c7d8 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x588>
   5c7bb:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c7c0:	cmpw   $0x5d78,0x1(%rsi)
   5c7c6:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c7cc:	cmpw   $0x5d58,0x1(%rsi)
   5c7d2:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c7d8:	movzbl 0x1(%rsi),%edi
   5c7dc:	test   %dil,%dil
   5c7df:	jns    5c95b <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x70b>
   5c7e5:	mov    %edi,%eax
   5c7e7:	and    $0x1f,%eax
   5c7ea:	movzbl 0x2(%rsi),%edx
   5c7ee:	and    $0x3f,%edx
   5c7f1:	cmp    $0xdf,%dil
   5c7f5:	jbe    5c94b <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6fb>
   5c7fb:	movzbl 0x3(%rsi),%ecx
   5c7ff:	shl    $0x6,%edx
   5c802:	and    $0x3f,%ecx
   5c805:	or     %edx,%ecx
   5c807:	cmp    $0xf0,%dil
   5c80b:	jb     5c954 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x704>
   5c811:	movzbl 0x4(%rsi),%edi
   5c815:	and    $0x7,%eax
   5c818:	shl    $0x12,%eax
   5c81b:	shl    $0x6,%ecx
   5c81e:	and    $0x3f,%edi
   5c821:	or     %ecx,%edi
   5c823:	or     %eax,%edi
   5c825:	jmp    5c95b <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x70b>
   5c82a:	shl    $0xc,%eax
   5c82d:	or     %eax,%ecx
   5c82f:	mov    %ecx,%edi
   5c831:	mov    %edi,%eax
   5c833:	and    $0xffffffdf,%eax
   5c836:	add    $0xffffffbf,%eax
   5c839:	cmp    $0x1a,%eax
   5c83c:	jb     5c878 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x628>
   5c83e:	cmp    $0xaa,%edi
   5c844:	jb     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c84a:	mov    %r8,0x10(%rsp)
   5c84f:	mov    %r9d,%ebx
   5c852:	mov    %r10b,0x18(%rsp)
   5c857:	call   *0x978c3(%rip)        # f4120 <_DYNAMIC+0x2f0>
   5c85d:	movzbl 0x18(%rsp),%r10d
   5c863:	mov    %ebx,%r9d
   5c866:	mov    0x10(%rsp),%r8
   5c86b:	mov    0x20(%rsp),%rbx
   5c870:	test   %al,%al
   5c872:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c878:	movzbl -0x1(%r13,%r12,1),%eax
   5c87e:	test   %al,%al
   5c880:	jns    5c8c3 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x673>
   5c882:	movzbl -0x2(%r13,%r12,1),%ecx
   5c888:	cmp    $0xc0,%cl
   5c88b:	jge    5c8ab <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x65b>
   5c88d:	movzbl -0x3(%r13,%r12,1),%edx
   5c893:	cmp    $0xc0,%dl
   5c896:	jge    5c8b0 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x660>
   5c898:	movzbl -0x4(%r13,%r12,1),%esi
   5c89e:	and    $0x7,%esi
   5c8a1:	shl    $0x6,%esi
   5c8a4:	and    $0x3f,%edx
   5c8a7:	or     %esi,%edx
   5c8a9:	jmp    5c8b3 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x663>
   5c8ab:	and    $0x1f,%ecx
   5c8ae:	jmp    5c8bb <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x66b>
   5c8b0:	and    $0xf,%edx
   5c8b3:	shl    $0x6,%edx
   5c8b6:	and    $0x3f,%ecx
   5c8b9:	or     %edx,%ecx
   5c8bb:	shl    $0x6,%ecx
   5c8be:	and    $0x3f,%eax
   5c8c1:	or     %ecx,%eax
   5c8c3:	cmp    $0x20,%eax
   5c8c6:	ja     5c8de <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x68e>
   5c8c8:	mov    %eax,%ecx
   5c8ca:	movabs $0x100003e00,%rdx
   5c8d4:	bt     %rcx,%rdx
   5c8d8:	jb     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c8de:	cmp    $0x85,%eax
   5c8e3:	jb     5c999 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x749>
   5c8e9:	mov    %eax,%ecx
   5c8eb:	shr    $0x8,%ecx
   5c8ee:	cmp    $0x1f,%ecx
   5c8f1:	jg     5c90a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6ba>
   5c8f3:	test   %ecx,%ecx
   5c8f5:	je     5c922 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6d2>
   5c8f7:	cmp    $0x16,%ecx
   5c8fa:	jne    5c999 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x749>
   5c900:	cmp    $0x1680,%eax
   5c905:	sete   %al
   5c908:	jmp    5c942 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6f2>
   5c90a:	cmp    $0x20,%ecx
   5c90d:	je     5c932 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6e2>
   5c90f:	cmp    $0x30,%ecx
   5c912:	jne    5c999 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x749>
   5c918:	cmp    $0x3000,%eax
   5c91d:	sete   %al
   5c920:	jmp    5c942 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6f2>
   5c922:	movzbl %al,%eax
   5c925:	mov    0x977fc(%rip),%rcx        # f4128 <_DYNAMIC+0x2f8>
   5c92c:	movzbl (%rcx,%rax,1),%eax
   5c930:	jmp    5c942 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x6f2>
   5c932:	movzbl %al,%eax
   5c935:	mov    0x977ec(%rip),%rcx        # f4128 <_DYNAMIC+0x2f8>
   5c93c:	movzbl (%rcx,%rax,1),%eax
   5c940:	shr    $1,%al
   5c942:	test   $0x1,%al
   5c944:	je     5c999 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x749>
   5c946:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c94b:	shl    $0x6,%eax
   5c94e:	or     %edx,%eax
   5c950:	mov    %eax,%edi
   5c952:	jmp    5c95b <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x70b>
   5c954:	shl    $0xc,%eax
   5c957:	or     %eax,%ecx
   5c959:	mov    %ecx,%edi
   5c95b:	mov    %edi,%eax
   5c95d:	and    $0xffffffdf,%eax
   5c960:	add    $0xffffffbf,%eax
   5c963:	cmp    $0x1a,%eax
   5c966:	jb     5c999 <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x749>
   5c968:	cmp    $0xaa,%edi
   5c96e:	jb     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c974:	mov    %r8,%rbx
   5c977:	mov    %r9d,%r12d
   5c97a:	mov    %r10d,%r13d
   5c97d:	call   *0x9779d(%rip)        # f4120 <_DYNAMIC+0x2f0>
   5c983:	mov    %r13d,%r10d
   5c986:	mov    %r12d,%r9d
   5c989:	mov    %rbx,%r8
   5c98c:	mov    0x20(%rsp),%rbx
   5c991:	test   %al,%al
   5c993:	je     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c999:	cmpq   $0x0,0x38(%rsp)
   5c99f:	je     5c44d <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1fd>
   5c9a5:	mov    0x70(%rsp),%rdx
   5c9aa:	mov    %edx,%eax
   5c9ac:	and    $0x1,%al
   5c9ae:	mov    0x2c(%rsp),%ecx
   5c9b2:	cmp    $0x2,%cl
   5c9b5:	movzbl %cl,%ecx
   5c9b8:	movzbl %al,%eax
   5c9bb:	cmovne %ecx,%eax
   5c9be:	mov    %eax,0x2c(%rsp)
   5c9c2:	xor    %al,%dl
   5c9c4:	test   $0x1,%dl
   5c9c7:	je     5c44d <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1fd>
   5c9cd:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c9d2:	mov    0x38(%rsp),%rcx
   5c9d7:	cmp    0x68(%rsp),%rcx
   5c9dc:	jb     5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5c9e2:	mov    0x8(%rsp),%eax
   5c9e6:	mov    %al,(%rbx)
   5c9e8:	mov    0x30(%rsp),%rax
   5c9ed:	mov    %al,0x1(%rbx)
   5c9f0:	mov    %rcx,0x8(%rbx)
   5c9f4:	jmp    5c26d <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1d>
   5c9f9:	mov    0x20(%rsp),%rbx
   5c9fe:	jmp    5c26a <main::new::fences::flat_list_with::<false, main::new::lf::{closure#0}>+0x1a>
   5ca03:	lea    0x7fbb6(%rip),%r8        # dc5c0 <anon.8f41d7c7c50ccbd1fe45bd634df5dc5c.25.llvm.4658700848218263181>
   5ca0a:	mov    $0x6,%edx
   5ca0f:	mov    %r13,%rdi
   5ca12:	mov    %r12,%rsi
   5ca15:	mov    %r12,%rcx
   5ca18:	call   *0x976a2(%rip)        # f40c0 <_DYNAMIC+0x290>
   5ca1e:	lea    0x7fb6b(%rip),%r8        # dc590 <anon.8f41d7c7c50ccbd1fe45bd634df5dc5c.20.llvm.4658700848218263181>
   5ca25:	mov    $0x2,%edx
   5ca2a:	mov    %r13,%rdi
   5ca2d:	mov    %r12,%rsi
   5ca30:	mov    %r12,%rcx
   5ca33:	call   *0x97687(%rip)        # f40c0 <_DYNAMIC+0x290>

import Std

/-! Equivalence of the bounded draw arithmetic, for the US composition stream.
The ARM model uses words throughout. The independent model uses unbounded
nonnegative integers, including an unbounded count of primary draws. -/
namespace Partita

abbrev Word := BitVec 32
abbrev Bound := {b : Nat // 1 ≤ b ∧ b ≤ 65535}

def armNext (s : Word) : Word := 0x015a4e35#32 * s + 1

def armValue (next bound : Word) : Word :=
  let sample := 32767#32 &&& next.sshiftRight 16
  (bound * sample).sshiftRight 15

def pythonNext (s : Nat) : Nat := (0x015a4e35 * s + 1) &&& 0xffffffff

def pythonValue (next bound : Nat) : Nat :=
  ((next >>> 16 &&& 32767) * bound) >>> 15

theorem sameState (s : Word) : (armNext s).toNat = pythonNext s.toNat := by
  unfold armNext pythonNext
  rw [show 0xffffffff = 2^32 - 1 from rfl, Nat.and_two_pow_sub_one_eq_mod,
      BitVec.toNat_add, BitVec.toNat_mul, Nat.mod_add_mod]
  rfl

-- Masking the signed shift removes every sign extension bit.
theorem sameSample (x : Word) :
    (32767#32 &&& x.sshiftRight 16).toNat = x.toNat >>> 16 &&& 32767 := by
  have h : (32767#32 &&& x.sshiftRight 16) = (x >>> 16 &&& 32767#32) := by
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    simp only [BitVec.getLsbD_and, BitVec.getLsbD_sshiftRight, BitVec.getLsbD_ushiftRight]
    by_cases h : i < 16
    · simp [show 16 + i < 32 by omega, Nat.not_le.mpr hi, Bool.and_comm]
    · have m : (32767#32).getLsbD i = false := by
        have ht : 32767 < 2^i :=
          Nat.lt_of_lt_of_le (show 32767 < 2^15 by decide)
            (Nat.pow_le_pow_right (by decide) (by omega))
        rw [BitVec.getLsbD_ofNat, Nat.testBit_lt_two_pow ht, Bool.and_false]
      simp [m]
  rw [h, BitVec.toNat_and, BitVec.toNat_ushiftRight]
  rfl

theorem sameValue (x : Word) (b : Bound) :
    (armValue x (BitVec.ofNat 32 b.val)).toNat = pythonValue x.toNat b.val := by
  let sample := 32767#32 &&& x.sshiftRight 16
  have hs : sample.toNat < 32768 := by
    rw [show sample.toNat = _ from sameSample x,
        show 32767 = 2^15 - 1 from rfl, Nat.and_two_pow_sub_one_eq_mod]
    exact Nat.mod_lt _ (by decide)
  have hb := b.property.2
  have small : b.val * sample.toNat ≤ 65535 * 32767 :=
    Nat.mul_le_mul hb (by omega)
  let product := BitVec.ofNat 32 b.val * sample
  have hp : product.toNat = b.val * sample.toNat := by
    unfold product
    rw [BitVec.toNat_mul, BitVec.toNat_ofNat, Nat.mod_eq_of_lt (show b.val < 2^32 by omega)]
    exact Nat.mod_eq_of_lt (by omega)
  have sign : product.msb = false := by
    rw [BitVec.msb_eq_false_iff_two_mul_lt, hp]
    omega
  change (product.sshiftRight 15).toNat = _
  rw [BitVec.sshiftRight_eq_of_msb_false sign, BitVec.toNat_ushiftRight, hp,
      Nat.mul_comm, show sample.toNat = _ from sameSample x]
  rfl

def armRun (s count : Word) : List Bound → List Nat × Nat × Nat
  | [] => ([], s.toNat, count.toNat)
  | b :: bs =>
    let next := armNext s
    let rest := armRun next (count + 1) bs
    ((armValue next (BitVec.ofNat 32 b.val)).toNat :: rest.1, rest.2)

def pythonRun (s count : Nat) : List Bound → List Nat × Nat × Nat
  | [] => ([], s, count % 2^32)
  | b :: bs =>
    let next := pythonNext s
    let rest := pythonRun next (count + 1) bs
    (pythonValue next b.val :: rest.1, rest.2)

-- Rejected drafts still consume draws. Both sides receive the same requests.
theorem sameStream (bs : List Bound) (s count : Word) (n : Nat)
    (h : count.toNat = n % 2^32) :
    armRun s count bs = pythonRun s.toNat n bs := by
  induction bs generalizing s count n with
  | nil => simp [armRun, pythonRun, h]
  | cons b bs ih =>
    have hc : (count + 1).toNat = (n + 1) % 2^32 := by
      rw [BitVec.toNat_add, h, Nat.mod_add_mod]
      rfl
    simp only [armRun, pythonRun, ih (armNext s) (count + 1) (n + 1) hc,
               sameValue, sameState]

#print axioms sameStream
end Partita

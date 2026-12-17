// Hidden testbench for double_multiplier (two operands). It only drives stimulus and records what the DUT
// returns; the Python grader decides pass or fail. Operands come from double_multiplier.hex (one line per
// operation: a then b). The source and the sink stall at random, from SEED.
// All stimulus changes and all sampling happen at the falling edge, so a transfer is exactly a
// rising edge with stb and ack both high.
`timescale 1ns/1ps
module tb_double_multiplier_hidden;
  parameter SEED = 1;
  parameter MAX_OPS = 65536;
  parameter MAX_CYCLES_PER_OP = 6000;

  reg clk = 0;
  reg rst = 1;
  reg [64-1:0] input_a = 0, input_b = 0;
  reg input_a_stb = 0, input_b_stb = 0, output_z_ack = 0;
  wire [64-1:0] output_z;
  wire output_z_stb, input_a_ack, input_b_ack;

  double_multiplier dut(
    .input_a(input_a), .input_b(input_b),
    .input_a_stb(input_a_stb), .input_b_stb(input_b_stb),
    .output_z_ack(output_z_ack), .clk(clk), .rst(rst),
    .output_z(output_z), .output_z_stb(output_z_stb),
    .input_a_ack(input_a_ack), .input_b_ack(input_b_ack));

  reg [2*64-1:0] vec [0:MAX_OPS-1];
  integer n_ops, i, fd, seed, cycles, stall;
  reg done_a, done_b, got;

  always #5 clk = ~clk;

  initial begin
    seed = SEED;
    for (i = 0; i < MAX_OPS; i = i + 1) vec[i] = {2*64{1'bx}};
    $readmemh("double_multiplier.hex", vec);
    n_ops = 0;
    while (n_ops < MAX_OPS && vec[n_ops] !== {2*64{1'bx}}) n_ops = n_ops + 1;
    fd = $fopen("double_multiplier.trace", "w");
    $fwrite(fd, "ops %0d\n", n_ops);
    repeat (3) @(negedge clk);
    rst = 0;
    for (i = 0; i < n_ops; i = i + 1) begin
      cycles = 0;
      // operand a, offered after a random gap, held until taken
      stall = $unsigned($random(seed)) % 4;
      repeat (stall) @(negedge clk);
      input_a = vec[i][2*64-1:64]; input_a_stb = 1;
      done_a = 0;
      while (!done_a && cycles < MAX_CYCLES_PER_OP) begin
        if (input_a_ack) done_a = 1;
        @(negedge clk);
        cycles = cycles + 1;
      end
      input_a_stb = 0; input_a = ~vec[i][2*64-1:64];
      // operand b, the same way
      stall = $unsigned($random(seed)) % 4;
      repeat (stall) @(negedge clk);
      input_b = vec[i][64-1:0]; input_b_stb = 1;
      done_b = 0;
      while (!done_b && cycles < MAX_CYCLES_PER_OP) begin
        if (input_b_ack) done_b = 1;
        @(negedge clk);
        cycles = cycles + 1;
      end
      input_b_stb = 0; input_b = ~vec[i][64-1:0];
      // result: the sink is ready on about two cycles in three
      got = 0;
      while (!got && cycles < MAX_CYCLES_PER_OP) begin
        output_z_ack = ($unsigned($random(seed)) % 3) != 0;
        if (output_z_stb && output_z_ack) begin
          got = 1;
          $fwrite(fd, "z %0d %h\n", i, output_z);
        end
        @(negedge clk);
        cycles = cycles + 1;
      end
      output_z_ack = 0;
      if (!got) begin
        $fwrite(fd, "timeout %0d\n", i);
        $fclose(fd);
        $finish;
      end
    end
    // after the last result the DUT must not offer another one
    repeat (20) begin
      @(negedge clk);
      if (output_z_stb) begin
        $fwrite(fd, "extra\n");
        $fclose(fd);
        $finish;
      end
    end
    $fwrite(fd, "done\n");
    $fclose(fd);
    $finish;
  end
endmodule
